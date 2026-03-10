"""
NLP-based anonymization module.

Uses spaCy's French model (fr_core_news_md) when available, falling back to a
regex-only approach so the service starts without a GPU or large model download.
"""

import logging
import re
from typing import Tuple

logger = logging.getLogger("lexguard.anonymizer")

# Named entity labels we want to redact
_REDACT_LABELS = frozenset({"PER", "PERSON", "ORG", "GPE", "LOC", "FAC"})

# Regex patterns for common PII not always caught by NER
_PATTERNS = [
    # Matches 13-digit sequences as SIRET numbers.
    # Note: full Luhn validation is not performed here – over-redaction of long numeric
    # strings (e.g. certain case reference numbers) is an accepted trade-off for this
    # prototype. Upgrade to proper SIRET validation in production.
    (re.compile(r"\b\d{13}\b"), "[SIRET]"),
    (re.compile(r"\bFR\d{2}[0-9A-Z]{23}\b"), "[IBAN]"),
    # Email addresses
    (re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}"), "[EMAIL]"),
    # Phone numbers (FR format)
    (re.compile(r"\b(?:0|\+33)[1-9](?:[ .\-]?\d{2}){4}\b"), "[PHONE]"),
    # Dates  (dd/mm/yyyy or dd-mm-yyyy)
    (re.compile(r"\b\d{1,2}[/\-]\d{1,2}[/\-]\d{4}\b"), "[DATE]"),
    # IPv4 addresses
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "[IP]"),
]


def _try_load_spacy():
    """Load spaCy model lazily; return None if unavailable."""
    try:
        import spacy  # noqa: PLC0415

        return spacy.load("fr_core_news_md")
    except Exception:  # noqa: BLE001
        try:
            import spacy  # noqa: PLC0415

            return spacy.load("en_core_web_sm")
        except Exception:  # noqa: BLE001
            logger.warning("No spaCy model found – using regex-only anonymization")
            return None


_NLP = None  # lazy initialisation


def anonymize_text(text: str) -> Tuple[str, int]:
    """
    Anonymize *text* by replacing personally identifiable entities with
    placeholder tokens.

    Returns
    -------
    (anonymized_text, entity_count)
        entity_count is the total number of replacements performed.
    """
    global _NLP  # noqa: PLW0603

    entity_count = 0

    # ── spaCy NER pass ─────────────────────────────────────────────────────────
    if _NLP is None:
        _NLP = _try_load_spacy()

    if _NLP is not None:
        doc = _NLP(text)
        # Replace longest spans first to avoid offset drift
        replacements = []
        for ent in doc.ents:
            if ent.label_ in _REDACT_LABELS:
                replacements.append((ent.start_char, ent.end_char, f"[{ent.label_}]"))

        # Apply replacements from right to left
        for start, end, label in sorted(replacements, key=lambda x: x[0], reverse=True):
            text = text[:start] + label + text[end:]
            entity_count += 1

    # ── Regex pass ─────────────────────────────────────────────────────────────
    for pattern, replacement in _PATTERNS:
        new_text, n = pattern.subn(replacement, text)
        entity_count += n
        text = new_text

    return text, entity_count

"""Tests for the anonymizer module."""

import sys
import os

# Allow running from repo root: python -m pytest processing-service/tests/
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.anonymizer import anonymize_text  # noqa: E402


class TestAnonymizeText:
    def test_email_is_redacted(self):
        text = "Contactez jean.dupont@tribunal.fr pour plus d'informations."
        result, count = anonymize_text(text)
        assert "[EMAIL]" in result
        assert "jean.dupont@tribunal.fr" not in result
        assert count >= 1

    def test_phone_is_redacted(self):
        text = "Appelez le 06 12 34 56 78 dès que possible."
        result, count = anonymize_text(text)
        assert "[PHONE]" in result
        assert "06 12 34 56 78" not in result
        assert count >= 1

    def test_date_is_redacted(self):
        text = "L'audience a eu lieu le 15/03/2023."
        result, count = anonymize_text(text)
        assert "[DATE]" in result
        assert "15/03/2023" not in result

    def test_ip_address_is_redacted(self):
        text = "Connexion depuis 192.168.1.100."
        result, count = anonymize_text(text)
        assert "[IP]" in result
        assert "192.168.1.100" not in result

    def test_siret_is_redacted(self):
        text = "SIRET: 1234567890123"
        result, count = anonymize_text(text)
        assert "[SIRET]" in result
        assert "1234567890123" not in result

    def test_clean_text_unchanged(self):
        text = "Le tribunal a rendu son verdict."
        result, count = anonymize_text(text)
        # No regex patterns match → text should be structurally the same
        assert "tribunal" in result

    def test_empty_string(self):
        result, count = anonymize_text("")
        assert result == ""
        assert count == 0

    def test_returns_tuple(self):
        result = anonymize_text("test")
        assert isinstance(result, tuple)
        assert len(result) == 2

    def test_multiple_entities(self):
        text = "Email: a@b.com, tel: 01-23-45-67-89, ip: 10.0.0.1"
        result, count = anonymize_text(text)
        assert count >= 3

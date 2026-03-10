"""
app.py
──────
Streamlit frontend for Marianne-AI — an AI-powered audit tool for French
public policies.

Features
────────
• Clean chat interface (st.chat_input / st.chat_message).
• Persistent multi-turn memory stored in st.session_state.
• Automatic detection of ```plotly ... ``` blocks in the agent's response:
  the JSON spec is parsed and rendered via st.plotly_chart() so the user
  sees an interactive chart instead of raw JSON.
"""

from __future__ import annotations

import json
import re
from typing import Any

import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv

from agent import run_agent
from langchain_core.messages import BaseMessage

# ── Bootstrap ──────────────────────────────────────────────────────────────────
load_dotenv()

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Marianne-AI — Audit des politiques publiques",
    page_icon="🇫🇷",
    layout="wide",
)


# ── Helpers ────────────────────────────────────────────────────────────────────

# Regex that matches fenced ```plotly … ``` code blocks (non-greedy, DOTALL).
_PLOTLY_BLOCK_RE = re.compile(
    r"```plotly\s*(.*?)```",
    re.DOTALL | re.IGNORECASE,
)


def _render_response(text: str) -> None:
    """
    Render the agent's response inside an ``st.chat_message`` context.

    If the text contains one or more ```plotly JSON ``` blocks they are
    extracted, rendered as interactive Plotly charts via ``st.plotly_chart()``,
    and removed from the Markdown output so the user never sees raw JSON.

    Args:
        text: The raw response string returned by the agent.
    """
    # Split on plotly blocks so we can interleave text and charts.
    parts = _PLOTLY_BLOCK_RE.split(text)
    # split() with one capturing group returns: [before, match1, after, match2, ...]
    # i.e. even indices are text segments, odd indices are plotly JSON strings.

    for i, part in enumerate(parts):
        if i % 2 == 0:
            # Plain Markdown segment — render as-is (may be empty string).
            stripped = part.strip()
            if stripped:
                st.markdown(stripped)
        else:
            # Plotly JSON segment — try to parse and render.
            _try_render_plotly(part.strip())


def _try_render_plotly(json_str: str) -> None:
    """
    Parse a Plotly figure spec from a JSON string and render it.

    On parse failure the raw JSON is shown in a code block with an error
    banner so the user is never left with a blank section.

    Args:
        json_str: The raw JSON string extracted from a ```plotly``` block.
    """
    try:
        spec: dict[str, Any] = json.loads(json_str)
    except json.JSONDecodeError as exc:
        st.error(f"⚠️ Impossible de parser le graphique Plotly : {exc}")
        st.code(json_str, language="json")
        return

    try:
        fig = go.Figure(spec)
        st.plotly_chart(fig, use_container_width=True)
    except (ValueError, TypeError, KeyError) as exc:
        st.error(f"⚠️ Impossible de rendre le graphique Plotly : {exc}")
        st.code(json_str, language="json")


# ── Session state initialisation ───────────────────────────────────────────────

def _init_session() -> None:
    """Initialise Streamlit session state keys if not already set."""
    if "chat_history" not in st.session_state:
        # List of dict: {"role": "user"|"assistant", "content": str}
        # Used exclusively for rendering the chat UI.
        st.session_state.chat_history: list[dict[str, str]] = []

    if "agent_messages" not in st.session_state:
        # LangChain BaseMessage list passed to the agent for memory.
        st.session_state.agent_messages: list[BaseMessage] = []


# ── Sidebar ────────────────────────────────────────────────────────────────────

def _render_sidebar() -> None:
    """Render the sidebar with information and controls."""
    with st.sidebar:
        st.image(
            "https://upload.wikimedia.org/wikipedia/fr/thumb/5/50/"
            "Bloc_Marianne.svg/200px-Bloc_Marianne.svg.png",
            width=120,
        )
        st.title("Marianne-AI")
        st.caption("Audit des politiques publiques françaises")
        st.divider()

        st.markdown(
            """
**Comment utiliser Marianne-AI ?**

Posez vos questions sur les politiques publiques françaises, par exemple :

- *Quelle est l'évolution du budget de l'Éducation nationale ces 5 dernières années ?*
- *Quels sont les indicateurs du chômage par région en 2023 ?*
- *Analyse les dépenses de santé publique depuis 2015.*

L'agent recherche automatiquement les données officielles sur **data.gouv.fr**,
les analyse et génère des visualisations interactives.
            """
        )
        st.divider()

        if st.button("🗑️ Effacer la conversation", use_container_width=True):
            st.session_state.chat_history = []
            st.session_state.agent_messages = []
            st.rerun()

        st.divider()
        st.caption(
            "Données : [data.gouv.fr](https://www.data.gouv.fr) · "
            "MCP : [mcp.data.gouv.fr](https://mcp.data.gouv.fr)"
        )


# ── Main ───────────────────────────────────────────────────────────────────────

def main() -> None:
    """Entry point for the Streamlit application."""
    _init_session()
    _render_sidebar()

    # ── Header ─────────────────────────────────────────────────────────────────
    st.title("🇫🇷 Marianne-AI")
    st.markdown(
        "**Auditez les politiques publiques françaises** grâce aux données "
        "officielles de [data.gouv.fr](https://www.data.gouv.fr)."
    )
    st.divider()

    # ── Re-render existing conversation ────────────────────────────────────────
    for message in st.session_state.chat_history:
        with st.chat_message(message["role"]):
            if message["role"] == "assistant":
                _render_response(message["content"])
            else:
                st.markdown(message["content"])

    # ── User input ─────────────────────────────────────────────────────────────
    user_input: str | None = st.chat_input(
        "Posez votre question sur les politiques publiques françaises…"
    )

    if user_input:
        # Display user message immediately.
        with st.chat_message("user"):
            st.markdown(user_input)
        st.session_state.chat_history.append(
            {"role": "user", "content": user_input}
        )

        # Run the agent and stream the response.
        with st.chat_message("assistant"):
            with st.spinner("Marianne-AI analyse les données… ⏳"):
                try:
                    response_text, updated_messages = run_agent(
                        user_message=user_input,
                        history=st.session_state.agent_messages,
                    )
                except (RuntimeError, ValueError, ConnectionError, TimeoutError) as exc:
                    response_text = (
                        f"❌ Une erreur s'est produite : {exc}\n\n"
                        "Veuillez vérifier votre configuration (clé API, "
                        "accès réseau) et réessayer."
                    )
                    updated_messages = st.session_state.agent_messages

            # Render the response (with optional Plotly charts).
            _render_response(response_text)

        # Persist the updated conversation state.
        st.session_state.agent_messages = updated_messages
        st.session_state.chat_history.append(
            {"role": "assistant", "content": response_text}
        )


if __name__ == "__main__":
    main()

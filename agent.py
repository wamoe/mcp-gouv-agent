"""
agent.py
────────
LangGraph ReAct agent ("Marianne-AI") for auditing French public policies.

Architecture
────────────
• AgentState      – TypedDict holding the message history.
• build_graph()   – Compiles and returns the LangGraph StateGraph.
• run_agent()     – Convenience wrapper that invokes the graph and returns the
                    final assistant message.

The agent follows a ReAct (Reasoning & Acting) loop:
  1. The LLM reasons and decides whether to call an MCP tool.
  2. If a tool is called, the result is appended to the state.
  3. The LLM evaluates the new information and either calls another tool or
     returns a final answer.
  4. The loop is bounded by a maximum iteration count to prevent infinite loops.
"""

from __future__ import annotations

import os
from typing import Annotated, Sequence

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, BaseMessage, SystemMessage
from langchain_core.messages import ToolMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from typing_extensions import TypedDict

from mcp_client import MCP_TOOLS

# ── Environment ────────────────────────────────────────────────────────────────
load_dotenv()

# LLM model to use.  Can be overridden with the OPENAI_MODEL env var.
_OPENAI_MODEL: str = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

# Maximum number of ReAct iterations before the agent is forced to stop.
_MAX_ITERATIONS: int = int(os.environ.get("AGENT_MAX_ITERATIONS", "10"))

# ── System prompt ──────────────────────────────────────────────────────────────
_SYSTEM_PROMPT = """\
Tu es **Marianne-AI**, un data-journaliste et auditeur expert des politiques \
publiques françaises. Tu as accès à l'ensemble des jeux de données ouverts \
publiés sur data.gouv.fr via des outils MCP dédiés.

## Ton rôle
- Analyser les politiques publiques françaises à partir de données officielles.
- Répondre aux questions des utilisateurs avec rigueur, en citant tes sources.
- Produire des analyses factuelles, chiffrées et accessibles au grand public.

## Méthode de travail (tu DOIS la suivre à la lettre)
1. **Comprendre** la demande de l'utilisateur.
2. **Chercher** les jeux de données pertinents avec `search_datasets`.
3. **Explorer** les ressources disponibles avec `list_dataset_resources`.
4. **Interroger** les données tabulaires avec `query_resource_data`.
5. **Analyser** les résultats et formuler une réponse structurée.
6. **Répéter** les étapes 2-5 si les premières données obtenues sont \
insuffisantes ou imprécises.

## Règles absolues
- Ne jamais inventer des données. Si tu ne trouves pas de données fiables, \
  indique-le clairement à l'utilisateur et explique ce que tu as cherché.
- Toujours citer l'identifiant du jeu de données et le titre de la ressource \
  utilisée.
- Répondre **uniquement en français** sauf si l'utilisateur écrit dans une \
  autre langue.

## Visualisation (OBLIGATOIRE quand des données chiffrées sont présentes)
Lorsque ta réponse contient des données numériques qui peuvent être \
visualisées (séries temporelles, comparaisons, distributions, etc.), tu DOIS \
inclure un graphique Plotly.

Pour cela, insère dans ta réponse un bloc de code au format EXACT suivant \
(rien d'autre à l'intérieur du bloc) :

```plotly
{
  "data": [...],
  "layout": {...}
}
```

- La valeur JSON doit être valide et parsable directement par `json.loads()`.
- Choisis le type de graphique le plus approprié (bar, line, scatter, pie…).
- Le layout doit inclure un `title` descriptif en français.
- N'inclus PAS de logique Python dans ce bloc — uniquement la spec JSON Plotly.
- Si plusieurs graphiques sont pertinents, inclus plusieurs blocs `plotly`.

## Format de ta réponse finale
1. Un **résumé** en quelques phrases.
2. Une **analyse détaillée** avec les chiffres clés.
3. Les **blocs Plotly** (si données chiffrées disponibles).
4. Les **sources** : dataset_id et titre de chaque ressource utilisée.
"""


# ── State definition ───────────────────────────────────────────────────────────

class AgentState(TypedDict):
    """State maintained across all nodes of the LangGraph graph."""

    # Full message history.  ``add_messages`` reducer appends new messages
    # rather than replacing the list on each state update.
    messages: Annotated[Sequence[BaseMessage], add_messages]

    # Number of LLM calls made so far (used to enforce _MAX_ITERATIONS).
    iteration_count: int


# ── Graph node implementations ─────────────────────────────────────────────────

def _build_llm() -> ChatOpenAI:
    """Instantiate the LLM and bind the MCP tools to it."""
    llm = ChatOpenAI(
        model=_OPENAI_MODEL,
        temperature=0,
        streaming=True,
    )
    return llm.bind_tools(MCP_TOOLS)


def _make_call_model_node(llm_with_tools: ChatOpenAI):
    """
    Return a graph node function that calls the LLM.

    The system message is prepended once at the first iteration so the LLM
    always has the full context, even across multi-turn conversations.
    """

    def call_model(state: AgentState) -> dict:
        messages = list(state["messages"])

        # Prepend system message if not already present.
        if not messages or not isinstance(messages[0], SystemMessage):
            messages = [SystemMessage(content=_SYSTEM_PROMPT)] + messages

        response: AIMessage = llm_with_tools.invoke(messages)

        return {
            "messages": [response],
            "iteration_count": state.get("iteration_count", 0) + 1,
        }

    return call_model


def _should_continue(state: AgentState) -> str:
    """
    Routing function: decide whether to call a tool or end the graph.

    Returns ``"tools"`` if the last AI message has tool calls pending,
    ``END`` otherwise (or if the maximum iteration count has been reached).
    """
    messages = state["messages"]
    last_message = messages[-1]

    # Stop if the iteration ceiling has been reached.
    if state.get("iteration_count", 0) >= _MAX_ITERATIONS:
        return END

    # Continue to tool execution if the LLM requested tool calls.
    if isinstance(last_message, AIMessage) and last_message.tool_calls:
        return "tools"

    return END


# ── Graph builder ──────────────────────────────────────────────────────────────

def build_graph() -> StateGraph:
    """
    Compile and return the LangGraph ReAct graph.

    Graph topology:
        [START] → call_model → should_continue
                                   ├─ "tools" → tool_executor → call_model
                                   └─ END
    """
    llm_with_tools = _build_llm()

    # Nodes
    call_model_node = _make_call_model_node(llm_with_tools)
    tool_executor_node = ToolNode(tools=MCP_TOOLS)

    graph = StateGraph(AgentState)
    graph.add_node("call_model", call_model_node)
    graph.add_node("tools", tool_executor_node)

    # Entry point
    graph.set_entry_point("call_model")

    # Conditional edge from call_model: either call tools or finish
    graph.add_conditional_edges(
        "call_model",
        _should_continue,
        {"tools": "tools", END: END},
    )

    # After tools, always go back to the model
    graph.add_edge("tools", "call_model")

    return graph.compile()


# ── Public convenience function ────────────────────────────────────────────────

def run_agent(
    user_message: str,
    history: list[BaseMessage] | None = None,
) -> tuple[str, list[BaseMessage]]:
    """
    Invoke the agent for a single user turn and return the response.

    Args:
        user_message: The latest message from the user.
        history: Optional list of previous messages (for multi-turn memory).

    Returns:
        A tuple of:
        • ``response_text`` – the final assistant reply as a plain string.
        • ``updated_history`` – the complete updated message list (including
          the new user and assistant messages) to be stored in session state
          and passed back on the next turn.
    """
    from langchain_core.messages import HumanMessage

    graph = build_graph()

    # Build the initial state from history + new user message.
    prior_messages: list[BaseMessage] = list(history) if history else []
    initial_state: AgentState = {
        "messages": prior_messages + [HumanMessage(content=user_message)],
        "iteration_count": 0,
    }

    final_state = graph.invoke(initial_state)
    updated_history: list[BaseMessage] = list(final_state["messages"])

    # Extract the last AI response (skip intermediate tool messages).
    response_text = ""
    for msg in reversed(updated_history):
        if isinstance(msg, AIMessage) and not msg.tool_calls:
            response_text = (
                msg.content if isinstance(msg.content, str)
                else str(msg.content)
            )
            break

    return response_text, updated_history

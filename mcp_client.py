"""
mcp_client.py
─────────────
Robust JSON-RPC 2.0 client for the French government's public MCP server
(https://mcp.data.gouv.fr/mcp).

The module exposes three LangChain @tool functions that the LangGraph agent
can call autonomously:
  • search_datasets      – full-text search over data.gouv.fr catalogue
  • list_dataset_resources – enumerate downloadable files of a dataset
  • query_resource_data  – query tabular content of a single resource file
"""

from __future__ import annotations

import json
import os
import uuid
from typing import Any

import requests
from dotenv import load_dotenv
from langchain_core.tools import tool

# ── Configuration ──────────────────────────────────────────────────────────────
load_dotenv()

# Allow overriding the server URL via environment variable for local development.
MCP_SERVER_URL: str = os.environ.get(
    "MCP_SERVER_URL", "https://mcp.data.gouv.fr/mcp"
)

# HTTP session reused across calls for connection pooling.
_SESSION = requests.Session()
_SESSION.headers.update(
    {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
)

# Timeout in seconds for MCP requests (connect, read).
_REQUEST_TIMEOUT: tuple[int, int] = (10, 60)


# ── Low-level JSON-RPC helper ──────────────────────────────────────────────────

def _jsonrpc_call(method: str, params: dict[str, Any]) -> Any:
    """
    Send a single JSON-RPC 2.0 request to the MCP server and return the
    ``result`` field, or raise a ``RuntimeError`` with the error message.

    Args:
        method: JSON-RPC method name (e.g. ``"tools/call"``).
        params: Parameters dict forwarded verbatim in the request body.

    Returns:
        The ``result`` value from the JSON-RPC response.

    Raises:
        RuntimeError: On HTTP error, timeout, or a JSON-RPC ``error`` response.
    """
    payload: dict[str, Any] = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": method,
        "params": params,
    }

    try:
        response = _SESSION.post(
            MCP_SERVER_URL,
            json=payload,
            timeout=_REQUEST_TIMEOUT,
        )
        response.raise_for_status()
    except requests.exceptions.Timeout as exc:
        raise RuntimeError(
            f"MCP server timed out while calling '{method}'."
        ) from exc
    except requests.exceptions.RequestException as exc:
        raise RuntimeError(
            f"HTTP error while calling MCP '{method}': {exc}"
        ) from exc

    # The server may use Streamable HTTP transport and wrap the response in an
    # SSE envelope.  Handle both plain JSON and single-event SSE frames.
    raw_text = response.text.strip()
    if raw_text.startswith("data:"):
        # Strip the SSE "data: " prefix and concatenate continuation lines.
        lines = [
            line[len("data:"):].strip()
            for line in raw_text.splitlines()
            if line.startswith("data:")
        ]
        raw_text = "".join(lines)

    try:
        body = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"Non-JSON response from MCP server: {raw_text[:200]}"
        ) from exc

    if "error" in body:
        err = body["error"]
        raise RuntimeError(
            f"MCP error {err.get('code', '?')}: {err.get('message', err)}"
        )

    return body.get("result")


def _call_tool(tool_name: str, arguments: dict[str, Any]) -> str:
    """
    Thin wrapper that calls a named MCP tool and serialises the result as a
    human-readable string suitable for the LangGraph agent.

    The MCP ``tools/call`` result is a list of content objects.  We join the
    ``text`` fields together so the agent receives a single coherent string.
    """
    try:
        result = _jsonrpc_call(
            method="tools/call",
            params={"name": tool_name, "arguments": arguments},
        )
    except RuntimeError as exc:
        # Return a friendly error string so the agent can adapt its strategy.
        return f"[MCP Error] {exc}"

    # Extract text content from the MCP content-block list.
    if isinstance(result, dict) and "content" in result:
        content_blocks = result["content"]
        if isinstance(content_blocks, list):
            parts: list[str] = []
            for block in content_blocks:
                if isinstance(block, dict):
                    text = block.get("text", "")
                    if text:
                        parts.append(str(text))
            return "\n".join(parts) if parts else str(result)

    return str(result)


# ── LangChain @tool definitions ────────────────────────────────────────────────

@tool
def search_datasets(query: str, page_size: int = 10) -> str:
    """
    Search for public datasets on data.gouv.fr using full-text keywords.

    Use this tool to discover relevant datasets when the user asks about a
    policy topic (e.g. "budget de l'État", "chômage", "éducation nationale").

    Args:
        query: French keywords describing the topic to search for.
        page_size: Maximum number of results to return (default 10, max 20).

    Returns:
        A JSON-formatted string listing matching datasets with their IDs,
        titles, and descriptions, or an error message if the request fails.
    """
    page_size = max(1, min(page_size, 20))  # clamp to safe range
    return _call_tool(
        tool_name="search_datasets",
        arguments={"query": query, "page_size": page_size},
    )


@tool
def list_dataset_resources(dataset_id: str) -> str:
    """
    List the downloadable resources (files) contained in a specific dataset.

    Call this after ``search_datasets`` to inspect what file formats are
    available (CSV, JSON, XLSX…) and retrieve each resource's ID.

    Args:
        dataset_id: The unique identifier of the dataset returned by
                    ``search_datasets``.

    Returns:
        A JSON-formatted string listing resources with their IDs, titles,
        formats, and URLs, or an error message if the dataset is not found.
    """
    return _call_tool(
        tool_name="list_dataset_resources",
        arguments={"dataset_id": dataset_id},
    )


@tool
def query_resource_data(
    resource_id: str,
    question: str,
    page_size: int = 50,
) -> str:
    """
    Query the tabular content of a dataset resource using natural language.

    The MCP server converts the question into a filter/aggregation query
    against the file and returns matching rows.  Ideal for CSV resources.
    Non-tabular formats (PDF, images) will return an error — in that case,
    try a different resource from the same dataset.

    Args:
        resource_id: The unique identifier of the resource returned by
                     ``list_dataset_resources``.
        question: A natural-language question about the data
                  (e.g. "total spending per ministry in 2023").
        page_size: Maximum number of rows to return (default 50, max 200).

    Returns:
        Tabular data as a JSON string, or an error message explaining why the
        resource could not be queried (e.g. non-tabular format, too large).
    """
    page_size = max(1, min(page_size, 200))  # clamp to safe range
    return _call_tool(
        tool_name="query_resource_data",
        arguments={
            "resource_id": resource_id,
            "question": question,
            "page_size": page_size,
        },
    )


# ── Exported tool list for the agent ──────────────────────────────────────────

#: All MCP tools exposed to the LangGraph agent.
MCP_TOOLS: list = [search_datasets, list_dataset_resources, query_resource_data]

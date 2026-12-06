"""Agent-actor context for MCP writes (spec/SPEC-memory-trust.md, Task 27).

The FastMCP middleware records the connecting client's name in a contextvar
for the duration of every tool call; the in-process API request layer adds it
as actor headers. Provenance is informational, not a security boundary: header
values are client-asserted and sanitized before they reach frontmatter.
"""

from __future__ import annotations

from contextvars import ContextVar

ACTOR_KIND_HEADER = "X-BM-Actor-Kind"
ACTOR_NAME_HEADER = "X-BM-Actor-Name"

AGENT_KIND = "agent"

# Set per MCP tool call by AgentActorMiddleware; None outside MCP (CLI, tests,
# background writers) — no headers are added then.
current_agent_name: ContextVar[str | None] = ContextVar("bm_agent_name", default=None)


def actor_headers() -> dict[str, str]:
    """Headers for the current request context; empty outside MCP tool calls."""
    name = current_agent_name.get()
    if not name:
        return {}
    return {ACTOR_KIND_HEADER: AGENT_KIND, ACTOR_NAME_HEADER: name}

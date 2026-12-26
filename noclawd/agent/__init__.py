"""Agent core: configuration, event model, and the agent facade.

NoclawdAgent is a thin orchestrator on top of mindchan.Agent. It composes
system prompts, builds the SDK agent with a SQLite memory backend and MCP
tools, runs turns, and persists run state to a JSONL event log.
"""

from .config import NoclawdConfig
from .events import AgentEvent, AgentState, AgentTurn, EventKind
from .facade import NoclawdAgent, create_agent
from .errors import NoclawdAgentError

__all__ = [
    "NoclawdAgent",
    "NoclawdConfig",
    "NoclawdAgentError",
    "AgentEvent",
    "AgentState",
    "AgentTurn",
    "EventKind",
    "create_agent",
]

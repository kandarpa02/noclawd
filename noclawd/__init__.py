"""Noclawd — a CLI coding agent built on the Mindchan SDK.

Noclawd mirrors the shape of Claude Code: an interactive chat loop plus
one-shot task execution, with skills, sub-agent delegation, MCP server
integration, and persistent session/resume. The heavy lifting (tool loop,
streaming, memory, skills, MCP) is delegated to the ``mindchan`` package.

Public surface:
    from noclawd import NoclawdAgent, NoclawdConfig, create_agent, load_skill_catalog
"""

from .agent import (
    AgentEvent,
    AgentState,
    AgentTurn,
    EventKind,
    NoclawdAgent,
    NoclawdAgentError,
    create_agent,
)
from .agent.config import NoclawdConfig
from .skills import SkillCatalog, load_skill_catalog

__all__ = [
    "NoclawdAgent",
    "NoclawdConfig",
    "NoclawdAgentError",
    "AgentEvent",
    "AgentState",
    "AgentTurn",
    "EventKind",
    "create_agent",
    "SkillCatalog",
    "load_skill_catalog",
    "__version__",
]

__version__ = "0.1.0"

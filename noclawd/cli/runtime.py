"""Runtime helpers shared by CLI commands.

A ``Runtime`` owns one configured Mindchan client (with skills, MCP, and
SQLite memory) plus the config and model it was built with, so subcommands
can share a single construction path.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from noclawd.agent.config import NoclawdConfig
from noclawd.agent.workflow import build_client


@dataclass
class Runtime:
    config: NoclawdConfig
    client: Any
    model: str | None

    async def aclose(self) -> None:
        if self.client is not None:
            await self.client.aclose()


def build_runtime(
    config: NoclawdConfig | None = None,
    *,
    model: str | None = None,
    permission_mode: str | None = None,
) -> Runtime:
    """Build a fully-wired Mindchan client for CLI use.

    ``model`` overrides the config model. ``permission_mode`` overrides the
    config permission mode (used by one-shot commands that don't need
    interactive approvals).
    """
    cfg = config or NoclawdConfig.load()
    if permission_mode:
        cfg.permission_mode = permission_mode
    if model:
        cfg.model = model
    client = build_client(cfg, interactive_approvals=True)
    return Runtime(config=cfg, client=client, model=model or cfg.model)

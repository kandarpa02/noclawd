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
    system_prompt: str | None = None,
    system_prompt_append: bool | None = None,
) -> Runtime:
    """Build a fully-wired Mindchan client for CLI use.

    ``model`` overrides the config model. ``permission_mode`` overrides the
    config permission mode (used by one-shot commands that don't need
    interactive approvals). ``system_prompt`` / ``system_prompt_append``
    override the config system prompt: the text, plus whether to layer it
    on top of the defaults (True) or replace them (False).
    """
    cfg = config or NoclawdConfig.load()
    if permission_mode:
        cfg.permission_mode = permission_mode
    if model:
        cfg.model = model
    if system_prompt is not None:
        cfg.system_prompt = system_prompt
    if system_prompt_append is not None:
        cfg.system_prompt_append = system_prompt_append
    client = build_client(cfg, interactive_approvals=True)
    return Runtime(config=cfg, client=client, model=model or cfg.model)

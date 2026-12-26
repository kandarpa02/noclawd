"""MCP server bridge over the Mindchan SDK.

All state (config files, running connections) is owned by
``mindchan.mcp.MCPManager``. These helpers keep the CLI thin.
"""

from __future__ import annotations

from typing import Any

from mindchan.mcp import MCPServerConfig, MCPManager

from noclawd.agent.config import NoclawdConfig
from noclawd.agent.errors import NoclawdAgentError


def _manager(config: NoclawdConfig | None = None) -> MCPManager:
    cfg = config or NoclawdConfig.load()
    return MCPManager(config_dir=str(cfg.mcp_config_dir))


def list_servers(config: NoclawdConfig | None = None) -> list[dict[str, Any]]:
    """Return one dict per configured MCP server (config-level, not running)."""
    manager = _manager(config)
    out: list[dict[str, Any]] = []
    for cfg in manager.load_configs():
        out.append({
            "name": cfg.name,
            "command": cfg.command,
            "args": list(cfg.args),
            "enabled": cfg.enabled,
            "timeout": cfg.timeout,
            "env": dict(cfg.env),
        })
    return out


def server_status(config: NoclawdConfig | None = None) -> list[dict[str, Any]]:
    """Return running-connection status dicts from the SDK."""
    return _manager(config).server_status()


def server_tools(name: str, config: NoclawdConfig | None = None) -> list[Any]:
    """Return FunctionTool objects for one server's running connection."""
    return _manager(config).get_tools_for_server(name)


async def install_server(
    name: str,
    command: str,
    *,
    args: list[str] | None = None,
    env: dict[str, str] | None = None,
    timeout: float = 30.0,
    enabled: bool = True,
    config: NoclawdConfig | None = None,
) -> dict[str, Any]:
    """Install (persist + connect) an MCP server.

    Secrets should be passed as ``${VAR}``` env references, never literal.
    """
    manager = _manager(config)
    cfg = MCPServerConfig(
        name=name,
        command=command,
        args=list(args or []),
        env=dict(env or {}),
        enabled=enabled,
        timeout=timeout,
    )
    try:
        return await manager.install(cfg)
    except Exception as exc:  # noqa: BLE001
        raise NoclawdAgentError(f"MCP install failed for {name!r}: {exc}") from exc


async def remove_server(name: str, config: NoclawdConfig | None = None) -> bool:
    """Remove an MCP server config and close its connection."""
    manager = _manager(config)
    return await manager.remove(name)

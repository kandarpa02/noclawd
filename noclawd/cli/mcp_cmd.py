"""``noclawd mcp`` subcommands.

Registered onto the ``mcp`` Typer app in :mod:`noclawd.cli.main`.
"""

from __future__ import annotations

import asyncio
import json
from typing import Optional

import typer

from noclawd.mcp import install_server, list_servers, remove_server, server_status


def register(app: typer.Typer) -> None:
    """Attach MCP commands to ``app``."""

    @app.command("list")
    def list_cmd() -> None:
        """List configured MCP servers."""
        servers = list_servers(None)
        if not servers:
            print("No MCP servers configured.")
            return
        print(f"{len(servers)} MCP server(s):")
        for s in servers:
            status = "on" if s.get("enabled") else "off"
            args = " ".join(s.get("args", []))
            print(f"  - {s['name']} ({status})  {s.get('command')} {args}".rstrip())

    @app.command("add")
    def add_cmd(
        name: str = typer.Argument(..., help="Server name."),
        command: str = typer.Argument(..., help="Executable to spawn (stdio)."),
        args: Optional[list[str]] = typer.Option(
            None, "--arg", "-a", help="Argument(s). Repeatable."
        ),
        env: Optional[str] = typer.Option(
            None, "--env", "-e", help="ENV=VALUE pairs, comma-separated. Use ${VAR} for secrets."
        ),
        timeout: float = typer.Option(30.0, help="Connection timeout seconds."),
    ) -> None:
        """Add (persist + connect) an MCP server."""
        env_map: dict[str, str] = {}
        if env:
            for pair in env.split(","):
                if "=" in pair:
                    k, v = pair.split("=", 1)
                    env_map[k.strip()] = v.strip()

        async def _go() -> None:
            result = await install_server(
                name, command, args=args, env=env_map, timeout=timeout
            )
            print(f"Added MCP server {result.get('name', name)} (connected={result.get('connected')})")

        asyncio.run(_go())

    @app.command("remove")
    def remove_cmd(name: str = typer.Argument(..., help="Server name to remove.")) -> None:
        """Remove an MCP server config and stop it."""
        ok = asyncio.run(remove_server(name))
        print("Removed." if ok else f"No MCP server named {name!r} found.")

    @app.command("status")
    def status_cmd() -> None:
        """Show running-connection status for MCP servers."""
        statuses = server_status(None)
        if not statuses:
            print("No running MCP servers.")
            return
        for s in statuses:
            print(f"  - {s.get('name')}: {s.get('state', s.get('status', 'unknown'))}")

    @app.command("export")
    def export_cmd(name: Optional[str] = typer.Argument(None, help="Optional server name to export. If omitted, exports all servers.")) -> None:
        """Export MCP server configuration as JSON.

        If a server name is given, only that server's config is exported.
        Otherwise, all configured servers are exported as a JSON array.
        The output can be re-imported with ``noclawd mcp add`` commands or
        piped to a file for later use.
        """
        from noclawd.mcp import list_servers

        servers = list_servers(None)

        if name:
            # Find the named server
            server = next((s for s in servers if s.get("name") == name), None)
            if server is None:
                raise typer.Exit(f"MCP server {name!r} not found in configuration.")
            # Export just that one server as a JSON object
            print(json.dumps(server, indent=2))
        else:
            # Export all servers as a JSON array
            print(json.dumps(servers, indent=2))

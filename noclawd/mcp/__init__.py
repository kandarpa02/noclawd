"""MCP server management for Noclawd.

Wraps ``mindchan.mcp`` so the CLI can list, install, and remove MCP
servers using the Claude-compatible ``mcpServers`` JSON format.
"""

from .bridge import (
    list_servers,
    install_server,
    remove_server,
    server_status,
    server_tools,
)

__all__ = [
    "list_servers",
    "install_server",
    "remove_server",
    "server_status",
    "server_tools",
]

from __future__ import annotations

import asyncio

import pytest

import noclawd.mcp.bridge as bridge
from noclawd.agent.config import NoclawdConfig
from noclawd.agent.errors import NoclawdAgentError


def test_list_servers(monkeypatch, tmp_path):
    class Config:
        name = "demo"
        command = "server"
        args = ["--stdio"]
        enabled = True
        timeout = 12
        env = {"TOKEN": "${TOKEN}"}

    class Manager:
        def __init__(self, config_dir):
            pass

        def load_configs(self):
            return [Config()]

    monkeypatch.setattr(bridge, "MCPManager", Manager)
    servers = bridge.list_servers(NoclawdConfig(mcp_config_dir=tmp_path))
    assert servers[0]["name"] == "demo"
    assert servers[0]["env"] == {"TOKEN": "${TOKEN}"}


def test_server_status(monkeypatch, tmp_path):
    class Manager:
        def __init__(self, config_dir):
            pass

        def server_status(self):
            return [{"name": "demo", "connected": True}]

    monkeypatch.setattr(bridge, "MCPManager", Manager)
    assert bridge.server_status(NoclawdConfig(mcp_config_dir=tmp_path))[0]["connected"]


def test_install_server(monkeypatch, tmp_path):
    class Manager:
        def __init__(self, config_dir):
            pass

        async def install(self, cfg):
            assert cfg.name == "demo"
            assert cfg.args == ["one"]
            assert cfg.env == {"TOKEN": "${TOKEN}"}
            return {"name": "demo", "connected": True}

    monkeypatch.setattr(bridge, "MCPManager", Manager)
    result = asyncio.run(bridge.install_server(
        "demo",
        "server",
        args=["one"],
        env={"TOKEN": "${TOKEN}"},
        config=NoclawdConfig(mcp_config_dir=tmp_path),
    ))
    assert result["connected"] is True


def test_install_server_wraps_errors(monkeypatch, tmp_path):
    class Manager:
        def __init__(self, config_dir):
            pass

        async def install(self, cfg):
            raise RuntimeError("connection refused")

    monkeypatch.setattr(bridge, "MCPManager", Manager)
    with pytest.raises(NoclawdAgentError, match="MCP install failed"):
        asyncio.run(bridge.install_server(
            "demo", "server", config=NoclawdConfig(mcp_config_dir=tmp_path)
        ))


def test_remove_server(monkeypatch, tmp_path):
    class Manager:
        def __init__(self, config_dir):
            pass

        async def remove(self, name):
            return name == "demo"

    monkeypatch.setattr(bridge, "MCPManager", Manager)
    assert asyncio.run(bridge.remove_server(
        "demo", NoclawdConfig(mcp_config_dir=tmp_path)
    ))

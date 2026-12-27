"""Tests for :mod:`noclawd.agent.config`."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from noclawd.agent.config import NoclawdConfig, default_mcp_config_dir, load as load_config


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for var in (
        "MINDCHAN_BASE_URL",
        "MINDCHAN_API_KEY",
        "MINDCHAN_SYSTEM_PROMPT",
        "MINDCHAN_MCP_CONFIG_DIR",
        "MINDCHAN_SKILLS_DIR",
    ):
        monkeypatch.delenv(var, raising=False)


def test_default_mcp_config_dir_uses_home():
    cfg = NoclawdConfig()
    assert cfg.mcp_config_dir == Path.home() / ".mindchan"


def test_default_mcp_config_dir_env(monkeypatch):
    monkeypatch.setenv("MINDCHAN_MCP_CONFIG_DIR", "/tmp/mcp-x")
    assert default_mcp_config_dir() == Path("/tmp/mcp-x")


def test_post_init_reads_env(monkeypatch):
    monkeypatch.setenv("MINDCHAN_BASE_URL", "http://local:9999/v1")
    monkeypatch.setenv("MINDCHAN_API_KEY", "sk-test")
    cfg = NoclawdConfig()
    assert cfg.base_url == "http://local:9999/v1"
    assert cfg.api_key == "sk-test"


def test_post_init_env_expands_user():
    cfg = NoclawdConfig(skills_dir=Path("~"))
    assert cfg.skills_dir == Path.home()


def test_defaults():
    cfg = NoclawdConfig()
    assert cfg.session_id == "default"
    assert cfg.permission_mode == "auto"
    assert cfg.medium_risk == "auto"
    assert cfg.workspace == "."
    assert cfg.system_prompt is None
    assert cfg.system_prompt_append is False
    assert cfg.max_turns is None


def test_load_reads_json_and_ignores_unknown(tmp_path):
    p = tmp_path / "config.json"
    p.write_text(
        json.dumps(
            {
                "model": "gpt-5.1-nano",
                "workspace": "/srv/ws",
                "permission_mode": "manual",
                "max_turns": 40,
                "compact_threshold": 55000,
                "system_prompt": "you are helpful",
                "some_future_key": "ignored",
            }
        )
    )
    cfg = NoclawdConfig.load(p)
    assert cfg.model == "gpt-5.1-nano"
    assert cfg.workspace == "/srv/ws"
    assert cfg.permission_mode == "manual"
    assert cfg.max_turns == 40
    assert cfg.compact_threshold == 55000
    assert cfg.system_prompt == "you are helpful"


def test_load_missing_file_returns_defaults():
    cfg = load_config(None)
    assert isinstance(cfg, NoclawdConfig)
    assert cfg.session_id == "default"


def test_load_expands_user(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"workspace": "~/workspace-x"}))
    cfg = NoclawdConfig.load(p)
    assert Path(cfg.workspace).expanduser() == Path.home() / "workspace-x"


def test_mcp_manager_builds_manager(tmp_path, monkeypatch):
    monkeypatch.setenv("MINDCHAN_MCP_CONFIG_DIR", str(tmp_path))
    cfg = NoclawdConfig()
    manager = cfg.mcp_manager
    assert manager is not None

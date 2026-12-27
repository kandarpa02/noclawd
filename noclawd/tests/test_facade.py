"""Tests for :mod:`noclawd.agent.facade` (state machine + event emission).

``NoclawdAgent.run`` builds its own client via ``build_client`` and drives a
turn via the module-level ``run_task``. Both are monkeypatched so the suite
never touches the network.
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from noclawd.agent.config import NoclawdConfig
from noclawd.agent.errors import NoclawdAgentError
from noclawd.agent.events import AgentState, EventKind
from noclawd.agent.facade import create_agent
import noclawd.agent.facade as facade


class _FakeClient:
    """Client stand-in returned by the patched ``build_client``."""

    def __init__(self) -> None:
        self.aclosed = 0

    async def aclose(self) -> None:
        self.aclosed += 1


@pytest.fixture(autouse=True)
def _patch_boundaries(monkeypatch):
    """Patch the facade's client + run boundaries; record run_task calls."""
    calls: dict[str, Any] = {}

    async def fake_run_task(client, message, model, **kw):
        calls["message"] = message
        calls["model"] = model
        calls["kwargs"] = kw
        return "the-answer"

    def fake_build_client(config):
        return _FakeClient()

    monkeypatch.setattr(facade, "run_task", fake_run_task)
    monkeypatch.setattr(facade, "build_client", fake_build_client)
    monkeypatch.setattr(facade, "_calls", calls)


def _agent(tmp_path, **kw):
    return create_agent(
        NoclawdConfig(workspace=str(tmp_path), storage_path=tmp_path / "s.db"),
        **kw,
    )


def test_agent_starts_idle(tmp_path):
    assert _agent(tmp_path).state == AgentState.IDLE


def test_agent_run_id_is_12_chars(tmp_path):
    assert len(_agent(tmp_path).run_id) == 12


def test_run_returns_and_transitions(monkeypatch, tmp_path):
    agent = _agent(tmp_path, model="gpt-5.1-nano", session_id="sess-1")
    out = asyncio.run(agent.run("hello", verify=False))
    assert out == "the-answer"
    assert agent.state == AgentState.DONE
    calls = facade._calls
    assert calls["message"] == "hello"
    assert calls["model"] == "gpt-5.1-nano"
    assert calls["kwargs"]["session_id"] == "sess-1"
    kinds = [e.kind for e in agent.events]
    assert EventKind.TURN_START in kinds
    assert EventKind.TURN_END in kinds
    assert EventKind.ERROR not in kinds


def test_run_state_change_pairs(monkeypatch, tmp_path):
    agent = _agent(tmp_path)
    asyncio.run(agent.run("hello"))
    transitions = [e for e in agent.events if e.kind == EventKind.STATE_CHANGE]
    pairs = [(e.data["from"], e.data["to"]) for e in transitions]
    assert ("idle", "running") in pairs
    assert ("running", "done") in pairs


def test_run_error_sets_error_state(monkeypatch, tmp_path):
    agent = _agent(tmp_path)

    async def boom(client, message, model, **kw):
        raise NoclawdAgentError("kaboom")

    monkeypatch.setattr(facade, "run_task", boom)

    with pytest.raises(NoclawdAgentError, match="kaboom"):
        asyncio.run(agent.run("hello"))
    assert agent.state == AgentState.ERROR
    assert [e.kind for e in agent.events].count(EventKind.ERROR) == 1


def test_events_persisted_to_jsonl(tmp_path):
    agent = _agent(tmp_path)
    assert agent.events == []
    expected_dir = tmp_path / ".noclawd" / "runs" / agent.run_id
    assert not (expected_dir / "events.jsonl").exists()
    asyncio.run(agent.run("hello"))
    assert (expected_dir / "events.jsonl").exists()
    assert len(agent.events) >= 1

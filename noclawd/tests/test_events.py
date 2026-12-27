"""Tests for :mod:`noclawd.agent.events`."""

from __future__ import annotations

from pathlib import Path

from noclawd.agent.events import (
    AgentEvent,
    AgentState,
    AgentTurn,
    EventKind,
    EventLog,
)


def test_event_kind_values():
    assert {k.value for k in EventKind} == {
        "turn.start",
        "turn.end",
        "text.delta",
        "text.complete",
        "tool.call",
        "tool.result",
        "state.change",
        "error",
        "info",
    }


def test_agent_state_values():
    assert AgentState.IDLE.value == "idle"
    assert AgentState.DONE.value == "done"
    assert AgentState.ERROR.value == "error"
    assert AgentState.WAITING_APPROVAL.value == "waiting_approval"


def test_agent_event_to_dict():
    ev = AgentEvent(kind=EventKind.INFO, data={"text": "hi"}, run_id="r1")
    d = ev.to_dict()
    assert d["kind"] == "info"
    assert d["run_id"] == "r1"
    assert d["text"] == "hi"
    assert "ts" in d
    assert "id" in d


def test_agent_event_from_dict_roundtrip(tmp_path):
    ev = AgentEvent(kind=EventKind.TOOL_CALL, data={"tool": "x"}, run_id="r")
    d = ev.to_dict()
    # EventLog.read parses the same shape
    log = EventLog(tmp_path)
    log.write(ev)
    parsed = EventLog.read(tmp_path)
    assert len(parsed) == 1
    assert parsed[0].kind == EventKind.TOOL_CALL


def test_agent_turn_properties():
    turn = AgentTurn(
        user_message="hello",
        run_id="r1",
        events=[
            AgentEvent(kind=EventKind.TOOL_CALL, data={"tool": "x"}),
            AgentEvent(kind=EventKind.TEXT_DELTA, data={"text": "hel"}),
            AgentEvent(kind=EventKind.TEXT_DELTA, data={"text": "lo"}),
        ],
    )
    assert turn.response_text == "hello"
    assert turn.ended_at is None


def test_event_log_write_read(tmp_path):
    log = EventLog(tmp_path)
    for i in range(3):
        log.write(AgentEvent(kind=EventKind.TOOL_CALL, data={"i": i}))
    got = EventLog.read(tmp_path)
    assert len(got) == 3
    assert [g.data["i"] for g in got] == [0, 1, 2]
    assert all(g.kind == EventKind.TOOL_CALL for g in got)


def test_event_log_read_missing_returns_empty(tmp_path):
    assert EventLog.read(tmp_path / "nope") == []


def test_event_log_transition(tmp_path):
    log = EventLog(tmp_path)
    log.transition(AgentState.RUNNING, "start")
    log.transition(AgentState.DONE, "end")
    got = EventLog.read(tmp_path)
    transitions = [g for g in got if g.kind == EventKind.STATE_CHANGE]
    assert len(transitions) == 2
    assert transitions[0].data["from"] == "idle"
    assert transitions[0].data["to"] == "running"
    assert log.state == AgentState.DONE

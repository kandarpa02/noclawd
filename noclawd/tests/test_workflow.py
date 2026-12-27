from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

from noclawd.agent import workflow
from noclawd.agent.config import NoclawdConfig


def test_dynamic_instructions_default():
    cb = workflow.build_dynamic_instructions(NoclawdConfig())
    assert "noclawd" in cb(None, None).lower()


def test_dynamic_instructions_replace():
    cfg = NoclawdConfig(system_prompt="ONLY THIS", system_prompt_append=False)
    cb = workflow.build_dynamic_instructions(cfg)
    assert cb(None, None) == "ONLY THIS"


def test_dynamic_instructions_append():
    cfg = NoclawdConfig(system_prompt="EXTRA", system_prompt_append=True)
    cb = workflow.build_dynamic_instructions(cfg)
    text = cb(None, None)
    assert text.startswith("You are noclawd") or "##" in text
    assert text.endswith("EXTRA")


def test_build_client_wires_sdk(monkeypatch, tmp_path):
    captured = {}

    class FakeMemory:
        def __init__(self, path):
            captured["memory"] = path

    class FakeMCP:
        def __init__(self, config_dir):
            captured["mcp"] = config_dir

    class FakeClient:
        def __init__(self, **kwargs):
            captured["client"] = kwargs

    monkeypatch.setattr(workflow, "SQLiteStore", FakeMemory)
    monkeypatch.setattr(workflow, "MCPManager", FakeMCP)
    monkeypatch.setattr(workflow, "MindchanClient", FakeClient)

    cfg = NoclawdConfig(
        base_url="http://model/v1",
        api_key="key",
        workspace=str(tmp_path),
        storage_path=tmp_path / "memory.db",
        mcp_config_dir=tmp_path / "mcp",
        permission_mode="manual",
        medium_risk="manual",
        max_turns=7,
        verbose=True,
    )
    client = workflow.build_client(cfg)
    assert isinstance(client, FakeClient)
    assert captured["memory"] == str(tmp_path / "memory.db")
    assert captured["mcp"] == str(tmp_path / "mcp")
    assert captured["client"]["base_url"] == "http://model/v1"
    assert captured["client"]["permission_mode"] == "manual"
    assert captured["client"]["max_turns"] == 7
    assert callable(client.instructions)


def test_terminal_approval_handler(monkeypatch):
    handler = workflow._make_terminal_approval()
    monkeypatch.setattr("builtins.input", lambda prompt="": "yes")
    request = SimpleNamespace(operation="shell", parameters={"cmd": "ls"}, impact="low")
    assert asyncio.run(handler(request)) is True


def test_terminal_approval_handler_defaults_no(monkeypatch):
    handler = workflow._make_terminal_approval()
    monkeypatch.setattr("builtins.input", lambda prompt="": "")
    request = SimpleNamespace(operation="shell", parameters={}, impact="")
    assert asyncio.run(handler(request)) is False


def test_project_instructions_are_appended(monkeypatch, tmp_path):
    (tmp_path / "CLAUDE.md").write_text("Use pytest.")
    (tmp_path / "AGENTS.md").write_text("Keep changes small.")
    text = workflow.build_dynamic_instructions(
        NoclawdConfig(workspace=str(tmp_path))
    )(None, None)
    assert "Project Instructions: CLAUDE.md" in text
    assert "Use pytest." in text
    assert "Project Instructions: AGENTS.md" in text
    assert "Keep changes small." in text


def test_project_instruction_missing_files_are_ignored(tmp_path):
    text = workflow.build_dynamic_instructions(
        NoclawdConfig(workspace=str(tmp_path))
    )(None, None)
    assert "Project Instructions:" not in text


def test_ensure_mcp_started_calls_manager_once():
    class Manager:
        def __init__(self):
            self.calls = 0

        async def start_all(self):
            self.calls += 1
            return []

    manager = Manager()
    client = SimpleNamespace(mcp_manager=manager)
    asyncio.run(workflow.ensure_mcp_started(client))
    asyncio.run(workflow.ensure_mcp_started(client))
    assert manager.calls == 2


def test_run_task_streams_and_appends_verification(monkeypatch, tmp_path):
    events = [
        SimpleNamespace(type="raw_response_event", data=SimpleNamespace(delta="ignored")),
        SimpleNamespace(type="run_item_stream_event", item=SimpleNamespace(type="tool_call_item", raw_item=SimpleNamespace(name="todo_write"))),
    ]

    async def stream_events():
        for event in events:
            yield event

    class FakeClient:
        verbose = False

        async def chat_box(self, model, message, **kwargs):
            self.args = (model, message, kwargs)
            return SimpleNamespace(stream_events=stream_events, final_output="answer")

    report = SimpleNamespace(
        ok=True,
        failures=[],
        summary=lambda: "\n\n## Verification Report\nAll gates passed.",
    )
    monkeypatch.setattr(workflow, "run_verification_gates", lambda ws: report)

    client = FakeClient()
    out = asyncio.run(workflow.run_task(
        client, "fix it", "test-model", session_id="sess", verify=True, workspace=str(tmp_path)
    ))
    assert out.startswith("answer")
    assert "Verification Report" in out
    assert client.args[0] == "test-model"
    assert client.args[1] == "fix it"
    assert client.args[2]["session_id"] == "sess"
    assert callable(client.args[2]["on_compaction"])


def test_run_task_verify_false_skips_gates(monkeypatch):
    class FakeClient:
        verbose = False

        async def chat_box(self, *args, **kwargs):
            async def stream_events():
                if False:
                    yield None
            return SimpleNamespace(stream_events=stream_events, final_output="answer")

    monkeypatch.setattr(
        workflow,
        "run_verification_gates",
        lambda ws: pytest.fail("verification should be skipped"),
    )
    out = asyncio.run(workflow.run_task(FakeClient(), "task", "model", verify=False))
    assert out == "answer"

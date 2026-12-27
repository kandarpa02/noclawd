from __future__ import annotations

import asyncio
from types import SimpleNamespace

from noclawd.agent import tasks


def test_todo_session_scopes_sdk_context():
    async def probe():
        async with tasks.todo_session("session-a"):
            items = tasks.read_todos("session-a")
            assert isinstance(items, list)

    asyncio.run(probe())


def test_render_todos_empty():
    assert "no task list yet" in tasks.render_todos("missing-session")


def test_render_todos(monkeypatch):
    monkeypatch.setattr(tasks, "_todo_manager", lambda: SimpleNamespace(read=lambda sid: [
        SimpleNamespace(content="Write test", status="completed", priority="high"),
        SimpleNamespace(content="Run test", status="in_progress", priority="medium"),
    ]))
    text = tasks.render_todos("session-a")
    assert "Tasks (2) [session-a]" in text
    assert "[x] (H) Write test" in text
    assert "[~] (M) Run test (in progress)" in text
    assert "1/2 complete" in text


def test_compaction_observer(capsys):
    observe = tasks.make_compaction_observer("test")
    observe({
        "tokens_before": 900,
        "tokens_after": 100,
        "source_item_count": 12,
        "summary": "keep facts",
    })
    out = capsys.readouterr().out
    assert "[test] context compacted: 12 items" in out
    assert "keep facts" in out


def test_effective_compaction_threshold(monkeypatch):
    monkeypatch.setenv(tasks._COMPACT_ENV, "1234")
    assert tasks.effective_compaction_threshold() == 1234


def test_list_compaction_checkpoints(monkeypatch):
    class Memory:
        def list_compaction_checkpoints(self, *args, **kwargs):
            return [{"source_item_count": 4}]

    assert tasks.list_compaction_checkpoints(SimpleNamespace(memory=Memory()), "s") == [
        {"source_item_count": 4}
    ]


def test_list_compaction_checkpoints_missing_memory():
    assert tasks.list_compaction_checkpoints(SimpleNamespace(), "s") == []


def test_render_compaction_no_checkpoints(monkeypatch):
    monkeypatch.setattr(tasks, "effective_compaction_threshold", lambda: 500)
    monkeypatch.setattr(tasks, "list_compaction_checkpoints", lambda *a, **k: [])
    assert "threshold = 500" in tasks.render_compaction(SimpleNamespace(), "s")
    assert "No compaction checkpoints" in tasks.render_compaction(SimpleNamespace(), "s")

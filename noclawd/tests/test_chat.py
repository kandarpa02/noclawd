from __future__ import annotations

from noclawd.cli import chat


def test_slash_exit():
    assert chat._slash(None, None, "/exit", "s") is True


def test_slash_unknown(capsys):
    assert chat._slash(None, None, "/wat", "s") is False
    assert "Unknown command" in capsys.readouterr().out


def test_slash_todos(monkeypatch, capsys):
    monkeypatch.setattr(
        "noclawd.agent.tasks.render_todos",
        lambda session: "Tasks [s]",
    )
    assert chat._slash(None, None, "/todos", "s") is False
    assert "Tasks [s]" in capsys.readouterr().out


def test_slash_skills_empty(monkeypatch, capsys):
    class Catalog:
        skills = []

    monkeypatch.setattr("noclawd.skills.load_skill_catalog", lambda cfg: Catalog())
    assert chat._slash(object(), None, "/skills", "s") is False
    assert "No skills available" in capsys.readouterr().out


def test_slash_mcp_empty(monkeypatch, capsys):
    monkeypatch.setattr("noclawd.mcp.list_servers", lambda cfg: [])
    assert chat._slash(object(), None, "/mcp", "s") is False
    assert "No MCP servers configured" in capsys.readouterr().out


def test_print_event_text_delta(capsys):
    from openai.types.responses import ResponseTextDeltaEvent

    event = type("Event", (), {"data": ResponseTextDeltaEvent(
        type="response.output_text.delta",
        content_index=0,
        item_id="item-1",
        logprobs=[],
        output_index=0,
        sequence_number=0,
        delta="Hi",
    )})()
    chat._print_event(event, "raw_response_event")
    assert capsys.readouterr().out == "Hi"

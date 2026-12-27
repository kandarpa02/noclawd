"""Shared pytest fixtures for the noclawd offline suite.

The suite imports the editable ``noclawd`` package and never performs a live
LLM call: the Mindchan client's I/O boundary is faked. To stay robust no
matter how ``pytest`` is launched, the repo root (which holds the ``noclawd``
package) is put on ``sys.path``.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

# Ensure the repo root (containing the editable `noclawd` package) is importable
# even when pytest is invoked from elsewhere without the venv on the path.
_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


def make_events() -> list:
    """The sequence of streamed events :mod:`chat` mirrors from the SDK.

    A text delta, then a tool call, then its output.
    """
    from openai.types.responses import (
        ResponseTextDeltaEvent,
        ResponseTextDelta,
        ResponseOutputItem,
    )

    delta = ResponseTextDeltaEvent(type="response.output_text.delta", delta="Hi ")
    tool = SimpleNamespace(
        type="tool_call_item",
        raw_item=SimpleNamespace(name="todo_write"),
        item=SimpleNamespace(output="ok"),
    )
    tool_out = SimpleNamespace(
        type="tool_call_output_item",
        raw_item=None,
        item=SimpleNamespace(output="wrote 1 todo"),
    )
    return [delta, tool, tool_out]


def fake_result(text: str = "done", events: Any = None) -> SimpleNamespace:
    """A streaming chat result with a ``final_output`` and drained events.

    Mirrors the SDK's streaming result shape closely enough for the
    noclawd call sites: ``stream_events()`` yields, and ``final_output``
    returns the assembled text.
    """
    async def _stream():
        for ev in (events if events is not None else []):
            yield ev

    result: SimpleNamespace = SimpleNamespace()
    result.stream_events = _stream
    result.final_output = text
    result.usage = {"input_tokens": 3, "output_tokens": 5}
    return result


class FakeClient:
    """Stands in for ``mindchan.MindchanClient`` with no network I/O.

    ``chat_box`` / ``stream`` return pre-built fake results and record their
    arguments so tests can assert on the call. ``close`` flips ``closed``.
    """

    def __init__(self, final: str = "final-output", events: Any = None) -> None:
        self.final = final
        self.events = events
        self.instructions: Any = None
        self.chat_box_calls: list[dict[str, Any]] = []
        self.stream_calls: list[dict[str, Any]] = []
        self.closed = False

    async def chat_box(self, model, message, **kwargs):
        self.chat_box_calls.append({"model": model, "message": message, **kwargs})
        return fake_result(self.final, self.events)

    async def stream(self, messages, model, **kwargs):
        self.stream_calls.append({"messages": messages, "model": model, **kwargs})
        return fake_result(self.final, self.events)

    async def close(self) -> None:
        self.closed = True


class FakeRuntime:
    """A :class:`noclawd.cli.runtime.Runtime` stand-in for CLI tests."""

    def __init__(self, client: FakeClient, model: str = "gpt-5.1-nano") -> None:
        self.client = client
        self.model = model
        self.config = None
        self.aclose_calls = 0

    async def aclose(self) -> None:
        self.aclose_calls += 1
        await self.client.close()


def make_runtime(client: FakeClient, model: str = "gpt-5.1-nano") -> FakeRuntime:
    return FakeRuntime(client, model)

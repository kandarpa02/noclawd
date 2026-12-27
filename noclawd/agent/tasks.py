"""Task management and context-compaction helpers for noclawd.

The Mindchan SDK already ships a built-in ``todo_write`` tool (an
in-memory, per-session ``TodoManager``) and a persistent context
compaction filter (summarizes older items once estimated context tokens
cross a threshold). This module wires both into noclawd so they are
deterministic and visible from the CLI:

* :func:`todo_session` binds the ``todo_write`` tool to a session for the
  duration of an agent run, so the model's task list lands in the session
  the user is actually driving (instead of the SDK's ``__default__``
  bucket) and can be read back with :func:`read_todos`.
* :func:`make_compaction_observer` produces an ``on_compaction`` callback
  that surfaces a concise notice when the SDK summarizes the context,
  reporting how many items were folded and the token savings.
* :func:`effective_compaction_threshold` and :func:`list_compaction_checkpoints`
  let the CLI report the active threshold and persisted checkpoints.

Everything here is intentionally defensive: the SDK internals it touches
are re-imported lazily so that a version drift degrades to a no-op
instead of crashing the CLI.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

__all__ = [
    "todo_session",
    "read_todos",
    "render_todos",
    "make_compaction_observer",
    "effective_compaction_threshold",
    "list_compaction_checkpoints",
    "render_compaction",
]

_COMPACT_ENV = "MINDCHAN_CONTEXT_COMPACTION_THRESHOLD_TOKENS"
_STATUS_MARK = {
    "pending": "[ ]",
    "in_progress": "[~]",
    "completed": "[x]",
}
_PRIORITY_TAG = {"high": "H", "medium": "M", "low": "L"}


def _todo_manager() -> Any:
    """Return the SDK's live todo manager (lazy, defensively)."""
    try:
        from mindchan.tools.todo_tool import todo_manager

        return todo_manager
    except Exception:  # pragma: no cover - SDK drift
        return None


@asynccontextmanager
async def todo_session(session_id: str) -> AsyncIterator[None]:
    """Bind the ``todo_write`` tool to ``session_id`` for the run.

    The SDK resolves a todo tool call's session from a context variable at
    tool-invoke time. ``Runner.run_streamed`` copies the caller's context
    into its run task, so setting the variable in the enclosing coroutine
    (this context manager) makes the model's task writes land in the right
    session bucket. Exiting the block restores the previous value.
    """
    try:
        from mindchan.tools.todo_tool import reset_session_id, set_session_id

        token = set_session_id(session_id)
    except Exception:  # pragma: no cover - SDK drift
        yield
        return
    try:
        yield
    finally:
        reset_session_id(token)


def read_todos(session_id: str) -> list[Any]:
    """Return the current todo items for ``session_id`` (empty if none)."""
    manager = _todo_manager()
    if manager is None:
        return []
    try:
        return manager.read(session_id)
    except Exception:  # pragma: no cover - SDK drift
        return []


def render_todos(session_id: str) -> str:
    """Render a human-readable task list for ``session_id``."""
    items = read_todos(session_id)
    if not items:
        return f"(no task list yet for session '{session_id}')"
    lines: list[str] = [f"Tasks ({len(items)}) [{session_id}]"]
    for item in items:
        content = getattr(item, "content", str(item))
        status = getattr(item, "status", "pending")
        priority = getattr(item, "priority", "medium")
        mark = _STATUS_MARK.get(status, "[?]")
        tag = _PRIORITY_TAG.get(priority, "?")
        note = " (in progress)" if status == "in_progress" else ""
        lines.append(f"  {mark} ({tag}) {content}{note}")
    done = sum(1 for item in items if getattr(item, "status", "") == "completed")
    lines.append(f"  {done}/{len(items)} complete")
    return "\n".join(lines)


def make_compaction_observer(tag: str = "noclawd") -> Any:
    """Build an ``on_compaction`` callback for ``MindchanClient.chat_box``.

    Invoked by the SDK whenever the persistent context filter summarizes
    older items. It prints a concise notice so compaction is never silent.
    """

    def _observe(checkpoint: dict[str, Any]) -> None:
        tokens_before = checkpoint.get("tokens_before", 0)
        tokens_after = checkpoint.get("tokens_after", 0)
        items = checkpoint.get("source_item_count", 0)
        summary = str(checkpoint.get("summary", "")).strip()
        print(
            f"\n[{tag}] context compacted: {items} items -> summary; "
            f"~{tokens_before} -> ~{tokens_after} tokens",
            flush=True,
        )
        if summary:
            preview = summary if len(summary) <= 240 else summary[:240] + "..."
            print(f"[{tag}]   {preview}", flush=True)

    return _observe


def effective_compaction_threshold() -> int:
    """Return the compaction threshold the SDK will actually use.

    Mirrors the SDK's own resolution (env var, falling back to its default)
    so the CLI can report the live value rather than a guess.
    """
    try:
        from mindchan.tools.compaction import _threshold_from_env

        return int(_threshold_from_env())
    except Exception:  # pragma: no cover - SDK drift
        return 100_000


def list_compaction_checkpoints(
    client: Any, session_id: str, user_id: str = "local"
) -> list[dict[str, Any]]:
    """Return persisted compaction checkpoints for the session, newest last."""
    memory = getattr(client, "memory", None)
    if memory is None:
        return []
    try:
        checkpoints = memory.list_compaction_checkpoints(
            session_id, user_id, active_only=False
        )
    except Exception:  # pragma: no cover - storage without checkpointing
        return []
    return list(checkpoints or [])


def render_compaction(client: Any, session_id: str, user_id: str = "local") -> str:
    """Render the active compaction threshold and stored checkpoints."""
    threshold = effective_compaction_threshold()
    lines = [f"Context compaction: threshold = {threshold} tokens"]
    checkpoints = list_compaction_checkpoints(client, session_id, user_id)
    if not checkpoints:
        lines.append("No compaction checkpoints stored for this session yet.")
    for index, checkpoint in enumerate(checkpoints, start=1):
        lines.append(
            f"  #{index} {checkpoint.get('source_item_count', '?')} items "
            f"-> ~{checkpoint.get('tokens_before', '?')} "
            f"(was ~{checkpoint.get('tokens_after', '?')})"
        )
    return "\n".join(lines)

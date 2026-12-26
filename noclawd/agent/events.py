"""Event model for agent runs.

Events are small, JSON-serializable records appended to a run's event log
(``events.jsonl``). They drive both the TUI display and post-hoc session
introspection. ``EventKind`` uses stable string values so logs survive
upgrades and are diffable.
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class EventKind(str, Enum):
    TURN_START = "turn.start"
    TURN_END = "turn.end"
    TEXT_DELTA = "text.delta"
    TEXT_COMPLETE = "text.complete"
    TOOL_CALL = "tool.call"
    TOOL_RESULT = "tool.result"
    STATE_CHANGE = "state.change"
    ERROR = "error"
    INFO = "info"


class AgentState(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    WAITING_USER = "waiting_user"
    WAITING_APPROVAL = "waiting_approval"
    ERROR = "error"
    DONE = "done"


@dataclass
class AgentEvent:
    kind: EventKind
    data: dict[str, Any]
    ts: float = field(default_factory=time.time)
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    run_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind.value, "ts": self.ts, "id": self.id, "run_id": self.run_id, **self.data}


@dataclass
class AgentTurn:
    """One user message + the agent's response to it."""

    user_message: str
    run_id: str
    events: list[AgentEvent] = field(default_factory=list)
    started_at: float = field(default_factory=time.time)
    ended_at: float | None = None
    transcript: list[dict[str, Any]] = field(default_factory=list)

    @property
    def response_text(self) -> str:
        return "".join(
            e.data.get("text", "") for e in self.events if e.kind == EventKind.TEXT_DELTA
        )


class EventLog:
    """Appends events to ``<run_dir>/events.jsonl`` and tracks state."""

    def __init__(self, run_dir: Path) -> None:
        self.path = run_dir / "events.jsonl"
        self.state = AgentState.IDLE

    def write(self, event: AgentEvent) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event.to_dict()) + "\n")

    def transition(self, new_state: AgentState, reason: str = "") -> AgentEvent:
        event = AgentEvent(
            kind=EventKind.STATE_CHANGE,
            data={"from": self.state.value, "to": new_state.value, "reason": reason},
        )
        self.state = new_state
        self.write(event)
        return event

    @classmethod
    def read(cls, run_dir: Path) -> list[AgentEvent]:
        path = run_dir / "events.jsonl"
        if not path.exists():
            return []
        out: list[AgentEvent] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            d = json.loads(line)
            out.append(
                AgentEvent(
                    kind=EventKind(d.pop("kind", "info")),
                    ts=d.pop("ts", 0.0),
                    id=d.pop("id", ""),
                    run_id=d.pop("run_id", None),
                    data=d,
                )
            )
        return out

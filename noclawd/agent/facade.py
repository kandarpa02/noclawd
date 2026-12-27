"""Noclawd agent facade.

NoclawdAgent composes a Mindchan client (skills + MCP + SQLite memory) via
:func:`noclawd.agent.workflow.build_client` and drives Claude-Code-style
turns with :func:`noclawd.agent.workflow.run_task`. It exposes a small
event-capture contract so the CLI can render progress and persist run logs.
"""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from .config import NoclawdConfig
from .errors import NoclawdAgentError
from .events import AgentEvent, AgentState, EventKind, EventLog
from .workflow import build_client, run_task


_calls: dict[str, Any] = {}


def create_agent(
    config: NoclawdConfig | None = None,
    *,
    model: str | None = None,
    session_id: str | None = None,
) -> "NoclawdAgent":
    """Convenience constructor.

    Parameters
    ----------
    config:
        Loaded configuration; defaults to ``NoclawdConfig.load()``.
    model:
        Model override. Falls back to the config model, then the SDK default.
    session_id:
        Session key; defaults to a fresh uuid hex.
    """
    return NoclawdAgent(config=config, model=model, session_id=session_id)


class NoclawdAgent:
    """One agent session bound to a config, model, and session id.

    Usage::

        agent = create_agent()
        text = asyncio.run(agent.run("refactor the parser module"))
    """

    def __init__(
        self,
        config: NoclawdConfig | None = None,
        *,
        model: str | None = None,
        session_id: str | None = None,
    ) -> None:
        self.config = config or NoclawdConfig.load()
        self.model = model or self.config.model
        self.session_id = session_id or self.config.session_id
        self.run_id = uuid.uuid4().hex[:12]
        run_root = Path(self.config.workspace).expanduser() / ".noclawd" / "runs"
        self._event_log = EventLog(run_root / self.run_id)
        self._state = AgentState.IDLE
        self._client: Any = None

    # -- lifecycle -------------------------------------------------------

    @property
    def state(self) -> AgentState:
        return self._state

    def _set_state(self, new: AgentState, reason: str = "") -> AgentEvent:
        event = self._event_log.transition(new, reason)
        event.run_id = self.run_id
        self._state = new
        return event

    def _emit(self, event: AgentEvent) -> None:
        event.run_id = self.run_id
        self._event_log.write(event)

    # -- execution -------------------------------------------------------

    async def _ensure_client(self) -> Any:
        if self._client is None:
            self._client = build_client(self.config)
        return self._client

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def run(
        self,
        message: str,
        *,
        user_id: str = "local",
        verify: bool = True,
        workspace: str | None = None,
    ) -> str:
        """Run one user message to completion; returns the final text.

        ``max_turns`` and ``permission_mode`` come from the config, matching
        the on-disk ``build_client`` contract. When ``verify`` is True,
        verification gates (git status + project tests) run afterwards and
        the report is appended to the returned text.
        """
        client = await self._ensure_client()
        self._set_state(AgentState.RUNNING, "turn start")
        self._emit(AgentEvent(kind=EventKind.TURN_START, data={"message": message}))
        try:
            final = await run_task(
                client,
                message,
                self.model or "default",
                session_id=self.session_id,
                user_id=user_id,
                verify=verify,
                workspace=workspace,
            )
        except Exception as exc:  # noqa: BLE001 - rewrap as agent error
            self._set_state(AgentState.ERROR, f"{type(exc).__name__}: {exc}")
            self._emit(AgentEvent(kind=EventKind.ERROR, data={"error": str(exc)}))
            raise NoclawdAgentError(str(exc)) from exc
        self._set_state(AgentState.DONE, "turn complete")
        self._emit(AgentEvent(kind=EventKind.TURN_END, data={"final": final}))
        return final

    # -- introspection ---------------------------------------------------

    @property
    def events(self) -> list[AgentEvent]:
        return self._event_log.read(self._event_log.path.parent)

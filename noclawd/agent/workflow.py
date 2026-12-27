"""Noclawd agent core.

Builds a fully-wired Mindchan client (skills, MCP, workspace DB, memory)
and drives a Claude-Code-style task loop for the CLI.
"""

from __future__ import annotations

import os
from typing import Any

from mindchan import MindchanClient, SQLiteStore
from mindchan.mcp import MCPManager

from .config import NoclawdConfig
from .prompts import build_instructions
from .tasks import make_compaction_observer, todo_session
from .verification import run_verification_gates


def build_dynamic_instructions(config: NoclawdConfig):
    """Return the per-turn system-prompt callback for a configured client.

    Behaviour is driven by ``config.system_prompt`` (the custom text) and
    ``config.system_prompt_append`` (how it is applied):

    - no custom text               -> the default noclawd instructions only.
    - text + ``append`` is False  -> the text fully replaces the defaults.
    - text + ``append`` is True   -> the text is layered on top of the
      defaults, so built-in behaviour is kept and extended.

    Returned as a callback ``(context, agent) -> str`` so the skill catalog
    is recomputed every turn (a skill installed/created mid-session is
    discoverable immediately) while provider prompt caching is preserved when
    the resulting text is unchanged.
    """
    custom = (config.system_prompt or "").strip()
    append = config.system_prompt_append and bool(custom)

    def _instructions(_context: Any, _agent: Any) -> str:
        if not custom:
            return build_instructions(config.workspace)
        if append:
            return f"{build_instructions(config.workspace)}\n\n# Custom instructions\n{custom}"
        return custom

    return _instructions


def _make_terminal_approval():
    """Terminal y/N approval handler for manual permission mode."""

    async def _handler(request: Any) -> bool:
        operation = getattr(request, "operation", str(request))
        parameters = getattr(request, "parameters", {})
        impact = getattr(request, "impact", "")
        print(f"\n[noclawd] Approval required: {operation}", flush=True)
        if isinstance(parameters, dict):
            for key, value in list(parameters.items())[:8]:
                print(f"  {key}: {value}", flush=True)
        if impact:
            print(f"  impact: {impact}", flush=True)
        answer = input("[noclawd] Allow? [y/N] ").strip().lower()
        return answer in ("y", "yes")

    return _handler


async def ensure_mcp_started(client: MindchanClient) -> None:
    """Start configured MCP servers once before the SDK builds agent tools."""
    manager = getattr(client, "mcp_manager", None)
    if manager is None:
        return
    try:
        await manager.start_all()
    except Exception:
        # Individual server failures are handled by MCPManager.start_all.
        return


def build_client(
    config: NoclawdConfig,
    *,
    permission_mode: str | None = None,
    interactive_approvals: bool = True,
) -> MindchanClient:
    """Create a MindchanClient wired for noclawd.

    - Workspace honors MINDCHAN_WORKSPACE (default: cwd).
    - Personal skills come from config.skills_dir or ~/.mindchan/skills.
    - MCP servers load from config.mcp_config_dir (Claude-style JSON).
    - Manual permission mode gets a terminal y/N approval prompt.
    - A custom ``config.system_prompt`` replaces or (with
      ``config.system_prompt_append``) layers on top of the default per-turn
      system instructions.
    """
    mode = permission_mode or config.permission_mode
    os.environ.setdefault("MINDCHAN_WORKSPACE", config.workspace)
    if config.skills_dir is not None:
        os.environ["MINDCHAN_SKILLS_DIR"] = str(config.skills_dir)
    # The SDK reads the context-compaction threshold from the environment at
    # chat time; apply an explicit config override so /compact reflects it.
    if config.compact_threshold is not None:
        os.environ["MINDCHAN_CONTEXT_COMPACTION_THRESHOLD_TOKENS"] = str(
            config.compact_threshold
        )

    client = MindchanClient(
        base_url=config.base_url,
        api_key=config.api_key,
        memory=SQLiteStore(str(config.storage_path)),
        mcp_manager=MCPManager(config_dir=str(config.mcp_config_dir)),
        permission_mode=mode,
        medium_risk=config.medium_risk,
        max_turns=config.max_turns,
        verbose=config.verbose,
        approval_handler=_make_terminal_approval()
        if interactive_approvals and mode == "manual"
        else None,
    )
    client.instructions = build_dynamic_instructions(config)
    return client


async def run_task(
    client: MindchanClient,
    message: str,
    model: str,
    *,
    session_id: str = "default",
    user_id: str = "local",
    verify: bool = True,
    workspace: str | None = None,
) -> str:
    """Run one agent task, streaming tool/agent events when verbose.

    When ``verify`` is True, verification gates (git status + project tests)
    are executed after the agent completes, and the resulting report is
    appended to the final output so evidence is always visible.
    """
    await ensure_mcp_started(client)

    # Bind the todo_write tool to this session so the model's task list lands
    # in the bucket the user is driving, and surface context compaction. The
    # whole turn (setup + stream consumption) runs inside the binding so the
    # contextvar is captured by the SDK's streamed run task.
    async with todo_session(session_id):
        result = await client.chat_box(
            model,
            message,
            session_id=session_id,
            user_id=user_id,
            on_compaction=make_compaction_observer(),
        )
        async for event in result.stream_events():
            if not client.verbose:
                continue
            etype = event.type
            if etype == "raw_response_event":
                from openai.types.responses import ResponseTextDeltaEvent

                if isinstance(event.data, ResponseTextDeltaEvent):
                    print(event.data.delta, end="", flush=True)
            elif etype == "run_item_stream_event":
                item_type = event.item.type
                if item_type == "tool_call_item":
                    print(f"\n[tool] {event.item.raw_item.name}()", flush=True)
                elif item_type == "tool_call_output_item":
                    print(f"[result] {event.item.output[:200]}", flush=True)

        output = result.final_output

        if verify:
            ws = workspace or os.environ.get("MINDCHAN_WORKSPACE", ".")
            report = run_verification_gates(ws)
            output = f"{output}\n{report.summary()}"
            if not report.ok and report.failures:
                print(report.summary(), flush=True)

    return output

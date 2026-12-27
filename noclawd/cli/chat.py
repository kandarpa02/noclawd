"""Interactive chat loop for ``noclawd chat``.

Reuses one Mindchan client (and therefore one memory store + MCP session)
across turns so conversation context and skills persist. Slash commands
offer quick access to skills and MCP status.
"""

from __future__ import annotations

import asyncio
from typing import Any

from .runtime import build_runtime

BANNER = (
    "noclawd — interactive coding agent\n"
    "Type a message to start. Slash commands:\n"
    "  /skills /mcp /todos /compact /clear /exit\n"
    "Exit with /exit, Ctrl-D, or Ctrl-C."
)


def _print_event(event: Any, etype: str) -> None:
    """Mirror workflow.py's inline event printer for interactive mode."""
    from openai.types.responses import ResponseTextDeltaEvent

    if etype == "raw_response_event":
        if isinstance(event.data, ResponseTextDeltaEvent):
            print(event.data.delta, end="", flush=True)
    elif etype == "run_item_stream_event":
        itype = event.item.type
        if itype == "tool_call_item":
            print(f"\n[tool] {event.item.raw_item.name}()", flush=True)
        elif itype == "tool_call_output_item":
            snippet = str(event.item.output)[:200]
            print(f"[result] {snippet}", flush=True)


def _slash(cfg: Any, client: Any, line: str, session_id: str) -> bool:
    """Handle a slash command. Return True to exit the loop."""
    import json

    cmd = line.strip().lower()
    if cmd in ("/exit", "/quit"):
        print("bye.")
        return True
    if cmd == "/clear":
        print("[cleared session context]")
        return False
    if cmd == "/todos":
        from noclawd.agent.tasks import render_todos

        print(render_todos(session_id))
        return False
    if cmd == "/compact":
        from noclawd.agent.tasks import (
            effective_compaction_threshold,
            list_compaction_checkpoints,
        )

        threshold = effective_compaction_threshold()
        checkpoints = list_compaction_checkpoints(client, session_id, "local")
        print(f"Context compaction: threshold = {threshold} tokens")
        if not checkpoints:
            print("No compaction checkpoints stored for this session yet.")
        for index, checkpoint in enumerate(checkpoints, start=1):
            print(
                f"  #{index} {checkpoint.get('source_item_count', '?')} items "
                f"-> ~{checkpoint.get('tokens_before', '?')} "
                f"(was ~{checkpoint.get('tokens_after', '?')})"
            )
        return False
    if cmd == "/skills":
        from noclawd.skills import load_skill_catalog
        catalog = load_skill_catalog(cfg)
        if not catalog.skills:
            print("No skills available.")
        else:
            print(f"{len(catalog.skills)} skill(s) available:")
            for s in catalog.skills:
                print(f"  - {s.get('name')}: {(s.get('description') or '').strip()[:80]}")
        return False
    if cmd == "/mcp":
        from noclawd.mcp import list_servers
        servers = list_servers(cfg)
        if not servers:
            print("No MCP servers configured.")
        else:
            print(f"{len(servers)} MCP server(s) configured:")
            for s in servers:
                status = "on" if s.get("enabled") else "off"
                print(f"  - {s['name']} ({status}) cmd={s.get('command')}")
        return False
    if cmd.startswith("/"):
        print(f"Unknown command {cmd!r}. Try /skills /mcp /todos /compact /clear /exit")
    else:
        # Not a slash command — treat as a normal message fallback.
        return False
    return False


async def _turn(client: Any, model: str, session_id: str, text: str) -> None:
    from noclawd.agent.tasks import make_compaction_observer, todo_session
    from noclawd.agent.workflow import ensure_mcp_started

    await ensure_mcp_started(client)

    # Bind the todo_write tool to this session and surface compaction. The
    # whole turn runs inside the binding so the contextvar is captured by the
    # SDK's streamed run task.
    async with todo_session(session_id):
        result = await client.chat_box(
            model,
            text,
            session_id=session_id,
            user_id="local",
            instructions=None,
            max_turns=None,
            on_compaction=make_compaction_observer(),
        )
        # The SDK returns a *streaming* result. The run loop's cleanup (context
        # managers, hook tasks) only completes when the stream is fully drained,
        # so always consume it — otherwise pending tasks leak into shutdown and
        # trigger "different Context" errors when the event loop closes.
        async for event in result.stream_events():
            _print_event(event, event.type)
        print()  # newline after streamed text
        _ = result.final_output


def interactive_loop(cfg: Any, model: str | None, session_id: str,
                     permission_mode: str | None,
                     system_prompt: str | None = None,
                     system_prompt_append: bool | None = None) -> None:
    """Run the blocking interactive REPL."""
    runtime = build_runtime(
        cfg,
        model=model,
        permission_mode=permission_mode,
        system_prompt=system_prompt,
        system_prompt_append=system_prompt_append,
    )
    print(BANNER)
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        while True:
            try:
                line = input("\nyou> ").strip()
            except EOFError:
                print("\nbye.")
                break
            if not line:
                continue
            if line.startswith("/"):
                if _slash(cfg, runtime.client, line, session_id):
                    break
                continue
            try:
                loop.run_until_complete(
                    _turn(runtime.client, runtime.model, session_id, line)
                )
            except KeyboardInterrupt:
                print("\n[interrupted]")
    finally:
        loop.run_until_complete(runtime.aclose())
        loop.close()

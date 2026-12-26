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
    "Type a message to start. Slash commands: /skills /mcp /clear /exit\n"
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


def _slash(cfg: Any, client: Any, line: str) -> bool:
    """Handle a slash command. Return True to exit the loop."""
    import json

    cmd = line.strip().lower()
    if cmd in ("/exit", "/quit"):
        print("bye.")
        return True
    if cmd == "/clear":
        print("[cleared session context]")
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
        print(f"Unknown command {cmd!r}. Try /skills /mcp /clear /exit")
    else:
        # Not a slash command — treat as a normal message fallback.
        return False
    return False


async def _turn(client: Any, model: str, session_id: str, text: str) -> None:
    result = await client.chat_box(
        model,
        text,
        session_id=session_id,
        user_id="local",
        instructions=None,
        max_turns=None,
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
                     permission_mode: str | None) -> None:
    """Run the blocking interactive REPL."""
    runtime = build_runtime(cfg, model=model, permission_mode=permission_mode)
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
                if _slash(cfg, runtime.client, line):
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

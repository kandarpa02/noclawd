"""Noclawd CLI (Typer application).

Top-level commands:
    noclawd run <message>   one-shot task execution
    noclawd chat            interactive REPL
    noclawd version
    noclawd config

Sub-groups:
    noclawd skills ...      list / install / remove / show
    noclawd mcp ...         list / add / remove / status
"""

from __future__ import annotations

import asyncio
import json
from typing import Optional

import typer

from noclawd.agent.config import NoclawdConfig

app = typer.Typer(
    name="noclawd",
    help="noclawd — a CLI coding agent built on the Mindchan SDK.",
    no_args_is_help=True,
    add_completion=False,
)

skills_app = typer.Typer(help="Manage skills.")
mcp_app = typer.Typer(help="Manage MCP servers.")
app.add_typer(skills_app, name="skills")
app.add_typer(mcp_app, name="mcp")

# Attach the subcommand handlers.
from . import mcp_cmd, skills_cmd  # noqa: E402

skills_cmd.register(skills_app)
mcp_cmd.register(mcp_app)


@app.callback()
def root(
    ctx: typer.Context,
    config_path: Optional[str] = typer.Option(
        None, "--config", help="Path to a .noclawd config JSON file."
    ),
    model: Optional[str] = typer.Option(None, "--model", help="Override the model."),
    permission_mode: Optional[str] = typer.Option(
        None,
        "--permission-mode",
        help="auto | manual. Manual prompts before high/medium-risk actions.",
    ),
    system_prompt: Optional[str] = typer.Option(
        None,
        "--system-prompt",
        help="Custom system prompt text. Replaces the built-in agent instructions.",
    ),
    system_prompt_append: bool = typer.Option(
        False,
        "--append",
        help="Layer --system-prompt on top of the built-in instructions instead of replacing them.",
    ),
) -> None:
    """Global options (config, model, permission mode, system prompt)."""
    ctx.obj = {
        "config_path": config_path,
        "model": model,
        "permission_mode": permission_mode,
        "system_prompt": system_prompt,
        "system_prompt_append": system_prompt_append,
    }


def _cfg(ctx: typer.Context) -> NoclawdConfig:
    return NoclawdConfig.load(ctx.obj.get("config_path") if ctx.obj else None)


def _opts(ctx: typer.Context) -> dict:
    return {
        "model": (ctx.obj or {}).get("model"),
        "permission_mode": (ctx.obj or {}).get("permission_mode"),
        "system_prompt": (ctx.obj or {}).get("system_prompt"),
        "system_prompt_append": (ctx.obj or {}).get("system_prompt_append"),
    }


# ---------------------------------------------------------------------------
# noclawd run
# ---------------------------------------------------------------------------
@app.command("run")
def run_cmd(
    ctx: typer.Context,
    message: str = typer.Argument(..., help="The coding task to execute."),
    session_id: Optional[str] = typer.Option(
        None, "--session", help="Session id (resume an existing one)."
    ),
    no_verify: bool = typer.Option(
        False,
        "--no-verify",
        help="Skip post-task verification gates (git status + project tests).",
    ),
    workspace: Optional[str] = typer.Option(
        None, "--workspace", help="Workspace directory for verification gates."
    ),
) -> None:
    """Run a one-shot coding task and print the agent's final output.

    After the task completes, verification gates run: git status inspection
    and the project's detected test command. The report is appended to the
    output. Disable with --no-verify.
    """
    from . import output
    from .runtime import build_runtime
    from noclawd.agent.workflow import run_task

    cfg = _cfg(ctx)
    opts = _opts(ctx)
    model = opts.get("model") or cfg.model
    sid = session_id or cfg.session_id

    async def _go() -> None:
        runtime = build_runtime(
            cfg,
            model=model,
            permission_mode=opts.get("permission_mode"),
            system_prompt=opts.get("system_prompt"),
            system_prompt_append=opts.get("system_prompt_append"),
        )
        try:
            final = await run_task(
                runtime.client,
                message,
                model or "default",
                session_id=sid,
                user_id="local",
                verify=not no_verify,
                workspace=workspace or cfg.workspace,
            )
            output.final(final)
        finally:
            await runtime.aclose()

    try:
        asyncio.run(_go())
    except ValueError as exc:
        typer.secho(f"Config error: {exc}", fg="red", err=True)
        typer.echo(
            "Tip: set MINDCHAN_BASE_URL / MINDCHAN_API_KEY, add a model, "
            "or create .noclawd/config.json. Run 'noclawd config' to inspect.",
            err=True,
        )
        raise typer.Exit(code=2)


# ---------------------------------------------------------------------------
# noclawd chat
# ---------------------------------------------------------------------------
@app.command("chat")
def chat_cmd(
    ctx: typer.Context,
    session_id: Optional[str] = typer.Option(
        None, "--session", help="Session id (reuse context from a prior run)."
    ),
) -> None:
    """Start the interactive coding-agent REPL."""
    from . import chat

    cfg = _cfg(ctx)
    opts = _opts(ctx)
    sid = session_id or cfg.session_id
    try:
        chat.interactive_loop(
            cfg,
            model=opts.get("model"),
            session_id=sid,
            permission_mode=opts.get("permission_mode"),
            system_prompt=opts.get("system_prompt"),
            system_prompt_append=opts.get("system_prompt_append"),
        )
    except ValueError as exc:
        typer.secho(f"Config error: {exc}", fg="red", err=True)
        typer.echo(
            "Tip: set MINDCHAN_BASE_URL / MINDCHAN_API_KEY, add a model, "
            "or create .noclawd/config.json. Run 'noclawd config' to inspect.",
            err=True,
        )
        raise typer.Exit(code=2)


# ---------------------------------------------------------------------------
# noclawd git
# ---------------------------------------------------------------------------
git_app = typer.Typer(help="Inspect the git state of the workspace.")
app.add_typer(git_app, name="git")


@git_app.command("status")
def git_status_cmd(ctx: typer.Context) -> None:
    """Show branch, porcelain status, and diff stat for the configured workspace."""
    from pathlib import Path

    from noclawd.agent.verification import git_context

    cfg = _cfg(ctx)
    context = git_context(Path(cfg.workspace).expanduser())
    print(f"branch: {context['branch'] or '(not a git repository)'}")
    if context["status"]:
        print("changed:")
        print(context["status"])
    else:
        print("status: clean")
    if context["diff_stat"]:
        print("diff stat:")
        print(context["diff_stat"])


@git_app.command("diff")
def git_diff_cmd(ctx: typer.Context) -> None:
    """Show the current unstaged diff (`git diff`) for the configured workspace."""
    from noclawd.agent.verification import _run

    cfg = _cfg(ctx)
    code, out = _run("git diff", Path(cfg.workspace).expanduser(), timeout=30)
    if code != 0:
        typer.secho(out, fg="red", err=True)
        raise typer.Exit(code=code)
    print(out or "(no unstaged changes)")


# ---------------------------------------------------------------------------
# noclawd version / config
# ---------------------------------------------------------------------------
@app.command("version")
def version_cmd() -> None:
    """Show the noclawd version."""
    import importlib.metadata

    try:
        print(f"noclawd v{importlib.metadata.version('noclawd')}")
    except importlib.metadata.PackageNotFoundError:
        print("noclawd v0.1.0 (not installed via pip)")


@app.command("config")
def config_cmd(
    ctx: typer.Context,
    config_path: Optional[str] = typer.Option(None, help="Config JSON path."),
) -> None:
    """Print the effective configuration as JSON."""
    cfg = NoclawdConfig.load(config_path or (ctx.obj or {}).get("config_path"))
    print(json.dumps(cfg.__dict__, indent=2, default=str))


def entrypoint() -> None:
    """Console-script entry point."""
    app()


if __name__ == "__main__":
    entrypoint()

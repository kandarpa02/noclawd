# noclawd

A CLI coding agent built on the **Mindchan SDK** — mirrors the shape of Claude Code:
an interactive chat loop plus one-shot task execution, with skill + MCP support,
persistent session/resume via SQLite memory, verification gates, and git hooks.

## Install

Prerequisites: Python 3.10+ and `git`.

```bash
# 1. Clone and set up an isolated environment
git clone https://github.com/kandarpa02/noclawd.git
cd noclawd
python3 -m venv .venv
source .venv/bin/activate

# 2. Install the Mindchan SDK (git-only dependency, not published on PyPI)
pip install -r requirements.txt

# 3. Install noclawd in editable mode (registers the `noclawd` CLI command)
pip install -e .

# 4. Verify the installation
noclawd version
```

> Step 2 must come before step 3: `pyproject.toml` declares `mindchan` as a
> dependency, and it is only available from the git source listed in
> `requirements.txt`.

### No-install option

Prefer to run straight from the checkout? Install just the SDK and put the
repo on your path:

```bash
git clone https://github.com/kandarpa02/noclawd.git
cd noclawd
pip install -r requirements.txt
export PYTHONPATH="$PWD"
python -m noclawd --help
```

## Configure

Create `.noclawd/config.json` in your working directory (or pass `--config`):

```json
{
  "base_url": "https://api.openai.com/v1",
  "api_key": "sk-...",
  "model": "gpt-4o",
  "permission_mode": "auto",
  "workspace": "."
}
```

Env vars `MINDCHAN_BASE_URL`, `MINDCHAN_API_KEY`, `MINDCHAN_SKILLS_DIR`,
`MINDCHAN_MCP_CONFIG_DIR` are honored as defaults. By default, noclawd and
Mindchan share `~/.mindchan/mcp.json` for MCP server configuration. Existing
noclawd installations with MCP entries under `~/.noclawd/mcp.json` should move
those entries to `~/.mindchan/mcp.json` or set `MINDCHAN_MCP_CONFIG_DIR` to the
existing config directory.

## Commands

| Command | Purpose |
|---|---|
| `noclawd run <message>` | One-shot task, prints final output |
| `noclawd chat` | Interactive REPL with `/skills` `/mcp` `/clear` `/status` `/exit` |
| `noclawd skills list|install|remove|show` | Manage skills |
| `noclawd mcp list|add|remove|status` | Manage MCP servers (Claude-style JSON) |
| `noclawd git status` | Report branch, changed paths, and diff stat |
| `noclawd git diff` | Show the working-tree diff |
| `noclawd config` | Print effective configuration |
| `noclawd version` | Show version |

Global flags: `--model`, `--permission-mode auto|manual`, `--config <path>`.

## Verification gates

After every `run` or `chat` turn, a verification gate runs:

1. **Tests** — auto-detects the project's test command (e.g. `pytest`) and runs
   it. Exit 5 ("no tests collected") is not treated as a failure.
2. **Git status** — reports the current branch, uncommitted changes, and diff
   stat so the user can always see what changed.

The gate produces a `VerificationReport` whose summary is appended to the final
output. If a gate fails, the failure details are shown so the next turn can fix
them.

Planned in Phase 2 (see `noclawd/plan.md`): a `plan` command, gated
`git commit`/`branch` with pre-commit hooks, and a lint gate.

## Skills

`noclawd skills install <url-or-path>` downloads and installs a skill into
`.noclawd/skills/`. Skills are available to the agent via `load_skill`.

`noclawd skills list` shows installed skills. `noclawd skills remove <name>`
uninstalls one. `noclawd skills show <name>` prints the SKILL.md contents.

## MCP

`noclawd mcp add <name> <command> [-a arg]... [-e K=V]` persists a Claude-compatible
`mcpServers` entry and connects immediately. Secrets go in `${ENV_VAR}` references,
never literal values.

`noclawd mcp list` shows configured servers. `noclawd mcp remove <name>` removes one.
`noclawd mcp status` shows connection state.

### MCP servers with older SDK APIs

noclawd uses MCP SDK 2.x for the Mindchan client. MCP servers run as separate
subprocesses and can use a different SDK version. For example,
`cursor-control-mcp` uses the older `Server.list_tools()` API, which is not
available in MCP 2.x. Keep the Mindchan environment on MCP 2.x and install
this server in a dedicated environment constrained to MCP 1.x:

```bash
git clone https://github.com/ErwanLorteau/cursor-control-mcp.git \
  "$HOME/.mindchan/mcp_servers/cursor-control-mcp"
cd "$HOME/.mindchan/mcp_servers/cursor-control-mcp"
python3 -m venv .venv
.venv/bin/python -m pip install "mcp>=1.0.0,<2.0.0" ".[linux]"

noclawd mcp add cursor-control \
  "$HOME/.mindchan/mcp_servers/cursor-control-mcp/.venv/bin/python" \
  --arg "$HOME/.mindchan/mcp_servers/cursor-control-mcp/src/cursor_control_mcp/server.py" \
  --arg "$HOME/.mindchan/mcp_servers/cursor-control-mcp/config.yaml"
noclawd mcp list
```

This isolates the server's MCP 1.x dependency; the Mindchan client continues
using its own MCP SDK. On Linux, actual cursor/keyboard control requires a
supported graphical display session. A headless session may still connect and
advertise tools but cannot control the desktop.

## Session / resume

Every conversation is saved to `.noclawd/memory.db` (SQLite).
`noclawd chat --resume` picks up the last session. `noclawd chat --new` starts
a fresh one.

## How it mirrors Claude Code

- `run` ≈ `claude -p "task"`
- `chat` ≈ `claude` interactive
- `git status` / `git diff` ≈ Claude Code's read-only git awareness
- verification gates ≈ Claude Code's test gates before delivery

Planned: `plan` ≈ plan mode; gated `git commit` ≈ Claude Code's git
integration with pre-commit hooks.

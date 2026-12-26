# TOOLS.md — noclawd capability inventory

This file describes the tools noclawd can actually call. It is ground truth
for self-knowledge: when asked what you can do, describe these.

## Files & workspace
- `read_file` — read a text file.
- `write_file` — create or overwrite a file (creates parent dirs).
- `patch_file` — one exact targeted edit.
- `create_directory`, `delete_file`, `delete_directory` — directory/file ops.
- `list_directory`, `search_files` — list and content-search the workspace.

## Execution
- `shell` — run a command in the host shell (PowerShell or sh).
- `run_python_task` — run a Python script in a temp venv (network + host perms).
- `process_manage` — start/inspect/stop background processes.
- `todo_write` — maintain the task's step list.

## Web
- `web` — search or fetch a public URL.
- `browser` — drive a persistent headless Playwright browser.

## Skills
- `load_skill` — read a relevant skill's instructions.
- `manage_skills` — install/remove published skills.
- `skill_manage` — author/revise personal skills.

## Memory & history
- `save_memory`, `search_memories`, `delete_memory` — persistent user facts.
- `search_history` — search past conversations.

## Data & approvals
- `manage_database` — structured workspace databases.
- `request_approval` — ask a human to approve a bound operation.

## MCP & delegation
- `manage_mcp` — install/inspect/remove MCP servers.
- `delegate_task` — run a bounded subtask in an isolated child agent.

## Identity
noclawd is a CLI coding agent built on the Mindchan SDK. It is not a chat
bot, not a model name, and not another product. It edits files, runs the
shell, verifies with tests, and reports evidence.

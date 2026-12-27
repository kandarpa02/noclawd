# noclawd Architecture & Feature Plan

**Goal:** Build a model-agnostic, agentic CLI coding agent on the Mindchan SDK that mirrors Claude Code/OpenClaw capabilities while adding engineering rigor, shell-first operations, and native MCP/skill integration.

---

## 1. Core Architecture

### 1.1 Facade Layer
- `MindchanClient` wrapper exposing SDK as OpenAI-compatible client
- Config-driven model selection (OpenAI, Anthropic, local, HTTP)
- Permission mode (auto/manual), approval handling, risk policies
- Session persistence (chat history, memory, tool state)

### 1.2 Agent Runtime
- **Problem Frame:** Every request → Engineering Problem (Understand → Investigate → Hypothesize → Plan → Execute → Verify → Evaluate)
- **Reasoning Loop:** Structured prompts, tool selection, iterative observation
- **Subagent Orchestration:** Isolated delegation with filtered tool sets, bounded turns
- **Context Management:** Token tracking, compaction, persistent memory

### 1.3 Tool Registry
- **Shell-First:** All filesystem/system ops go through `run_shell` (PowerShell/ sh)
- **Minimal Surface:** Only dedicated tools for approvals, user interaction, subagents, MCP
- **MCP Bridge:** Native MCP client integration (discover, invoke, resources)
- **Skill Loader:** Load Claude/OpenClaw SKILL.md + resources on demand

---

## 2. Feature Mapping to Requirements

| # | Requirement | Implementation | SDK Reuse |
|---|-------------|----------------|----------|
|1|Model Agnostic|OpenAI-compatible client; support any HTTP model|SDK `OpenAIChatCompletionsModel` + config base_url|
|2|Agentic Runtime|Structured reasoning prompts + tool-calling loop|SDK `Runner` + custom `RunConfig` with engineering prompts|
|3|Problem-Oriented|ProblemFrame workflow; each turn includes hypothesis/evaluation|Custom `MindchanClient` methods|
|4|Engineering Lifecycle|Explicit phases in prompts + verification enforcement|SDK `ApprovalHandler` + custom tooling|
|5|Shell-First Architecture|All file/git/package ops via `run_shell`|SDK `tools.shell` + dedicated wrappers|
|6|Filesystem Ops|Read/write/list/search via shell (not dedicated tools)|SDK `tools.shell` + path helpers|
|7|System Ops|Git, package managers, builds via shell|SDK `tools.shell` + process_manage|
|8|Process Management|Persistent REPL, background jobs, streaming|Custom `ChatREPL` + `process_manage`|
|9|Minimal Tool Surface|Only approvals, subagents, MCP, UI|SDK `tools.approval`, `delegate_task`|
|10|Specialized Tools|User prompts, approvals, subagents|SDK `ask_user`, `request_approval`|
|11|Native Claude Skills|Load SKILL.md, YAML frontmatter, progressive disclosure|SDK `load_skill`, `SkillManager`|
|12|Native OpenClaw Skills|Discovery, metadata, invocation via `manage_skills`|SDK `SkillManager` + `manage_skills`|
|13|MCP Support|Native MCP client, tool discovery, resources|SDK `MCPManager` + `build_manage_mcp_tool`|
|14|Project Instructions|Auto-load CLAUDE.md, AGENTS.md, SOUL.md|SDK `load_agent_instructions`|
|15|Specialized Agents|Independent subagents with own config/tools|SDK `DelegationManager`|
|16|Task Management|Planning, dependencies, progress via `todo_write`|SDK `tools.todo_tool` + custom task manager|
|17|Context Management|Token tracking, compaction, persistent memory|SDK `tools.compaction`, `StorageProvider`|
|18|Git Awareness|Pre-change git status inspection via shell|Shell scripts before edits|
|19|Hypothesis-Driven Debugging|Reproduce, instrument, root-cause via shell + tools|Custom debugging workflow|
|20|Verification Enforcement|Evidence tracking, test execution before finalize|SDK `ApprovalHandler` + test runner|
|21|Adaptive Testing|Detect project frameworks (pytest, npm test) and run|Shell discovery + test command execution|
|22|Diff Inspection|Show unified diffs before apply|Custom diff viewer using `search_files`|
|23|Human-in-the-Loop|Approval for destructive ops|SDK `request_approval`|
|24|Security|Workspace guard, permission enforcement|SDK `workspace.guard`|
|25|Extensibility|Custom tools via `create_tool`, skills, MCP|SDK `tools.base`|
|26|Dashboard Integration|Streaming, traces, terminal output|SDK `dashboard` events + custom UI hooks|
|27|Transparent Reporting|Evidence, failures, limitations|Custom reporting format|

---

## 3. Implementation Roadmap

### Phase 1: Core Facade & CLI (Week 1)
- [x] Config system (env, .noclawd/config.json)
- [x] Model selection & OpenAI compatibility
- [x] Basic REPL with streaming
- [x] Shell wrapper for filesystem ops
- [x] Permission/approval integration

### Phase 2: Engineering Workflow (Week 2)
- [x] ProblemFrame prompts for each request type
- [x] Verification enforcement (tests before finalize)
- [x] Git awareness hooks (status, diff, branch)
- [x] Task management (todo_write integration)
- [x] Context compaction & memory

### Phase 3: Skills & MCP (Week 3)
- [x] Native Claude/OpenClaw skill loading
- [x] MCP client integration
- [x] Skill discovery & invocation
- [x] Project instruction auto-load
- [x] Custom system prompt / agent identity (`--system-prompt`, `--append`, `MINDCHAN_SYSTEM_PROMPT`)

### Phase 4: Subagents & Orchestration (Week 4)
- [ ] Delegation manager with filtered tools
- [ ] Parallel subagent execution
- [ ] Sandbox isolation

### Phase 5: Advanced Engineering (Week 5)
- [ ] Hypothesis-driven debugging workflow
- [ ] Adaptive test discovery & execution
- [ ] Diff inspection UI
- [ ] Dashboard integration (streaming, approval UI)

### Phase 6: Polish & Documentation (Week 6)
- [ ] README, usage guide, config reference
- [ ] Integration tests
- [ ] Performance tuning

---

## 4. Detailed Design Sections

### 4.1 Config System
```yaml
# .noclawd/config.json
{
  "sdk": {
    "base_url": "https://api.openai.com/v1",
    "api_key": "${MINDCHAN_API_KEY}",
    "model": "gpt-4o-mini"
    /* or any OpenAI-compatible endpoint */
  },
  "agent": {
    "permission_mode": "auto",
    "medium_risk_policy": "manual",
    "max_turns": 20,
    "context_window": 8000
  },
  "workspace": {
    "root": ".",
    "skills_dir": ".noclawd/skills"
  },
  "tools": {
    "allowlist": ["read_file","write_file","shell","web","load_skill"]
  }
}
```

### 4.2 ProblemFrame Workflow
Each request is classified and processed through:
1. **Understand:** Parse intent, identify constraints, missing info
2. **Investigate:** Git status, test suite, dependencies
3. **Hypothesize:** Potential solutions, risks, verification needs
4. **Plan:** Concrete steps with dependencies, verification gates
5. **Execute:** Shell commands, tool calls, subagent delegation
6. **Verify:** Run tests, lint, diff inspection, evidence collection
7. **Evaluate:** Report outcomes, blockers, next steps

### 4.3 Shell-First Tool Implementation
```python
# noclawd/tools/shell.py
async def run_shell(command: str, workdir: str | None = None) -> ShellResult:
    """Execute shell command, capture stdout/stderr, exit code.
    Prefer this over dedicated file tools for complex ops.
    """
    result = await shell(command=command, workdir=workdir, timeout=300)
    return ShellResult(
        exit_code=result.exit_code,
        stdout=result.stdout.decode(),
        stderr=result.stderr.decode(),
        combined=result.combined.decode()
    )
```

### 4.4 Verification Gates
Before finalizing code changes:
- Run project’s test command (`npm test`, `pytest`, `cargo test`)
- Lint/format (`black`, `eslint`, `cargo fmt`)
- Diff inspection (show unified diff, ask for approval if > X lines)
- Git status check (no uncommitted changes before commit)

### 4.5 Subagent Design
```python
# noclawd/agent/delegation.py
class Subagent:
    def __init__(self, task: str, tools: list[str], max_turns: int = 6):
        self.task = task
        self.tools = tools
        self.context = "You are a focused subagent. Complete only the task."
    async def run(self) -> SubagentResult:
        # Isolated MindchanClient with filtered tools
        client = await MindchanClient.create(
            tools=self.tools,
            permission_mode="auto",
            max_turns=self.max_turns
        )
        return await client.chat(self.task)
```

### 4.6 Skill Loading
- Detect `SKILL.md` in project root or `noclawd/skills/`
- Parse YAML frontmatter → description, usage, resources
- Load on-demand via `noclawd skills load <name>`
- Progressive disclosure: show summary first, expand with `?` or explicit flag

### 4.7 MCP Integration
- Use SDK `MCPManager` to discover and connect servers
- Expose MCP tools as regular CLI commands (`noclawd mcp run <tool>`) 
- Support resources and prompts via SDK `build_manage_mcp_tool`

---

## 5. Verification & Testing Strategy

### 5.1 Unit Tests
- pytest for core logic (config parsing, tool routing)
- Mock shell calls, verify command generation

### 5.2 Integration Tests
- End-to-end REPL sessions with mock model responses
- Verify file creation, git operations, test execution

### 5.3 Smoke Tests
- `noclawd run "list files"` → matches workspace
- `noclawd skills list` → shows system + personal skills
- `noclawd mcp list` → shows connected servers

### 5.4 Acceptance Tests
- Clone a repo, run `noclawd fix bug <file>`
- Verify tests pass, diff approved, changes committed

---

## 6. Risk & Mitigation

| Risk | Mitigation |
|------|------------|
|Shell injection | Validate commands, restrict to workspace, use `shell` with proper quoting|
|Permission bypass | Enforce workspace guard, permission_mode enforcement|
|Model hallucination | Verification gates, evidence collection, diff inspection|
|Resource exhaustion | Context compaction, streaming, turn limits|
|Breaking changes | Version-locked SDK dependency, compatibility layer|

---

## 7. Deliverables

1. **noclawd package** (PyPI-ready)
2. **CLI entry points** (`noclawd`, `python -m noclawd`)
3. **Documentation** (README, config reference, skill guide)
4. **Integration tests** (GitHub Actions style)
5. **Demo workflow** (README example: "Add a new feature")

---

**Next Steps:**
- Implement Phase 2 (ProblemFrame + verification)
- Add Git awareness hooks
- Build task manager UI
- Integrate SDK `ApprovalHandler` for human-in-the-loop

*This plan reuses the full Mindchan SDK surface while adding the engineering rigor and shell-first workflow requested.*
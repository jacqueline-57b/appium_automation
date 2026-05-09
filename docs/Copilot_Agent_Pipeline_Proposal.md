# Copilot Agent Pipeline — Upgrade Proposal

> How to transform the existing 5-step manual workflow into an intelligent,
> largely autonomous pipeline driven by **GitHub Copilot Agent Mode**.

---

## 1. Current State & Pain Points

The existing pipeline (`workflow/WORKFLOW.md`) is well-structured, but every handoff
between agents is **manual**:

| Pain Point | Impact |
|---|---|
| User must copy-paste a different `#file:` invocation for each of the 5 steps | ~5 context switches per test case |
| User must manually save agent outputs to `workflow/tmp/*.md` | Easy to forget, causes downstream failures |
| No automatic loop for test-runner (user re-pastes failures by hand) | Slow iteration; breaks flow |
| Architect must ask user to navigate app to target screen for MCP | Friction; user must be at the right screen |
| No single entry point — user must read WORKFLOW.md to know where they are | Cognitive overhead |

**Goal**: The user types **one thing** — the pipeline runs end-to-end, autonomously,
and stops only when a human decision is genuinely required.

---

## 2. Enabling Technology: GitHub Copilot Agent Mode

GitHub Copilot's **Agent Mode** (VS Code Copilot Chat ≥ 0.22, generally available)
gives the AI the ability to:

| Capability | How it helps this pipeline |
|---|---|
| **Run terminal commands** | Preflight, test execution, lint checks — all automated |
| **Read & write files** | Agent saves `requirement.md`, `design.md`, `run_report.md` itself |
| **Use MCP tools** | Architect uses Appium MCP to verify locators without user navigation |
| **Loop on conditions** | Runner iterates automatically until PASSED or 5 retries exhausted |
| **Edit multiple files** | Coder edits Page Object + test file in one pass |

Agent Mode is invoked by switching to the **"Agent"** tab in VS Code Copilot Chat
(`Cmd+Shift+I` → Agent tab).

---

## 3. Proposed Architecture

### 3.1 Before vs After

```
BEFORE (current)                        AFTER (proposed)
─────────────────────────────────────   ────────────────────────────────────────
User opens Copilot Chat                 User opens Copilot Chat in Agent Mode
User pastes Step 1 invocation     →
Copilot responds                        User pastes ONE invocation:
User manually saves output to file        #file:workflow/agents/pipeline-agent.md
User pastes Step 2 invocation             I want to add: [description]
Copilot responds                          Case ID: TC-042
User manually saves output to file        Platform: iOS
User pastes Step 3 invocation     →
Copilot edits files                     Agent autonomously:
User runs lint check manually             Step 0: runs preflight --json, parses result
User pastes Step 4 invocation             Step 1: writes tc_042_requirement.md
User runs test manually                   Step 2: uses MCP to verify locators,
User pastes failure output                         writes tc_042_design.md
Copilot suggests fix                      Step 3: edits Page Object + test file,
User applies fix                                   runs lint check
User re-runs test manually                Step 4: runs test-quick.sh, auto-loops
...                                                up to 5x on failure
User pastes Step 5 invocation             Step 5: updates copilot-instructions.md,
Copilot responds                                   coding-rules.md, skills/
User runs cleanup                         Asks user: "Run cleanup?"
─────────────────────────────────────   ────────────────────────────────────────
~20 manual steps per test case          ~1 manual step per test case
```

### 3.2 Component Map

```
workflow/
├── agents/
│   ├── pipeline-agent.md      ← NEW: single Agent Mode entry point (orchestrator)
│   ├── add-test.md            ← keep (user-facing guide, updated with Agent Mode tip)
│   ├── test-analyst.md        ← keep (referenced by pipeline-agent)
│   ├── test-architect.md      ← keep (referenced by pipeline-agent)
│   ├── test-coder.md          ← keep (referenced by pipeline-agent)
│   ├── test-runner.md         ← keep (referenced by pipeline-agent)
│   └── test-summarizer.md     ← keep (referenced by pipeline-agent)
├── scripts/
│   ├── preflight.sh           ← keep (already has --json mode ✅)
│   ├── test-quick.sh          ← keep
│   ├── lint-check.sh          ← keep
│   └── cleanup-artifacts.sh   ← keep
└── skills/                    ← keep (referenced by pipeline-agent)

.github/
└── copilot-instructions.md    ← UPDATE: add Agent Mode section

.vscode/
├── mcp.json                   ← keep (Appium MCP config — not in git)
└── tasks.json                 ← NEW: VS Code task shortcuts
```

---

## 4. Implementation Plan (3 Phases)

### Phase 1 — Core Agent Mode (implement now)

**Files to create/update:**

| File | Action | Purpose |
|---|---|---|
| `workflow/agents/pipeline-agent.md` | **Create** | Master orchestrator for Agent Mode |
| `.github/copilot-instructions.md` | **Update** | Add Agent Mode workflow instructions |
| `.vscode/tasks.json` | **Create** | Quick keyboard shortcuts for common operations |

**User experience after Phase 1:**

```
In VS Code Copilot Chat (Agent tab):

#file:workflow/agents/pipeline-agent.md

I want to add: TC-042 — Compress single video from home screen
Platform: iOS
```

→ Agent runs the full pipeline autonomously.

---

### Phase 2 — MCP Enhancement (requires MCP server running)

The architect agent currently asks the user to navigate to the target screen manually.
With Agent Mode + Appium MCP, the agent can:

1. Use `mcp__appium__activate_app` to launch the app
2. Use `mcp__appium__find_element` to navigate to the screen
3. Use `mcp__appium__get_page_source` to dump the UI tree
4. Verify each locator before writing `design.md`

**Prerequisite**: `.vscode/mcp.json` must point to your Appium MCP server.

**MCP tool calls the agent will use:**

```
mcp__appium__get_page_source        → inspect UI tree
mcp__appium__find_element           → verify a single locator
mcp__appium__find_elements          → verify uniqueness
mcp__appium__execute_script         → mobile: commands for navigation
mcp__appium__click_element          → navigate to target screen
```

---

### Phase 3 — VS Code Extension (future, highest polish)

Build a lightweight VS Code extension that adds:

- A custom **sidebar panel** listing all active test cases with their pipeline status
- **Slash commands**: `@ai-cleaner /add-test`, `@ai-cleaner /run-pipeline TC-042`
- **Status indicators**: shows which step each TC is on (⬜ analyst → ⬜ architect → …)
- **Automatic context injection**: no need for `#file:` — extension injects the right files

This phase requires building a VS Code extension (TypeScript) and is a larger investment.
Estimated effort: 2–3 weeks.

---

## 5. Key Design Decisions

### Decision 1: pipeline-agent.md reads sub-agents, doesn't duplicate them

The pipeline orchestrator reads `test-analyst.md`, `test-architect.md`, etc. at runtime.
This means improvements to individual agents automatically improve the pipeline.

```
pipeline-agent.md (orchestrator)
    ├── reads: workflow/agents/test-analyst.md   (STEP 1)
    ├── reads: workflow/agents/test-architect.md  (STEP 2)
    ├── reads: workflow/agents/test-coder.md      (STEP 3)
    ├── reads: workflow/agents/test-runner.md     (STEP 4, up to 5x)
    └── reads: workflow/agents/test-summarizer.md (STEP 5)
```

### Decision 2: preflight.sh --json is the machine interface

The existing `--json` mode of `preflight.sh` is the agent's "eyes" for environment status.
The agent parses the JSON output and stops on errors without needing to interpret text.

### Decision 3: Escalation is still human-in-the-loop

The runner (Step 4) can fix: locator failures, timing issues, permission dialogs, A/B variants.
It **stops and asks the user** for: environment constraints, design errors, requirements errors.
This prevents the agent from silently making wrong architectural decisions.

### Decision 4: All file writes are explicit

The agent writes every artifact file itself:
- `tc_{id}_requirement.md` — after analyst completes
- `tc_{id}_design.md` — after architect completes
- `tc_{id}_run_report.md` — after each runner iteration

The user never needs to manually save chat output.

---

## 6. File Specifications

### 6.1 `workflow/agents/pipeline-agent.md` (the key new file)

See the actual file at `workflow/agents/pipeline-agent.md` for the full implementation.

Summary of what it does:

```
TRIGGER:  User pastes #file:pipeline-agent.md + description into Agent Mode chat

STEP 0    bash workflow/scripts/preflight.sh --json
          → parse JSON; stop if errors > 0

STEP 1    Read test-analyst.md, apply analyst protocol to user's description
          → write workflow/tmp/tc_{id}_requirement.md

STEP 2    Read test-architect.md, read requirement.md, check skills/
          → use MCP to verify each new locator
          → write workflow/tmp/tc_{id}_design.md

STEP 3    Read test-coder.md, read requirement.md + design.md
          → edit pages/{platform}/{feature}_page.py
          → edit tests/{platform}/test_{feature}.py
          → run: python -m py_compile + lint-check.sh

STEP 4    (loop, max 5)
          → bash workflow/scripts/test-quick.sh ... 2>&1
          → if PASSED: break
          → if FAILED: read test-runner.md, classify, fix, append run_report.md

STEP 5    Read test-summarizer.md
          → update .github/copilot-instructions.md (if qualifies)
          → update workflow/docs/coding-rules.md (if qualifies)
          → update workflow/skills/*.md (if qualifies)

CLEANUP   Ask user → bash workflow/scripts/cleanup-artifacts.sh {id}
```

### 6.2 `.vscode/tasks.json` (keyboard shortcuts)

Provides these VS Code tasks (`Cmd+Shift+P → Tasks: Run Task`):

| Task Name | Command | When to use |
|---|---|---|
| `preflight` | `bash workflow/scripts/preflight.sh` | Before starting pipeline |
| `run-test-ios` | `bash workflow/scripts/test-quick.sh ...` | Quick test execution |
| `run-test-android` | same, android variant | |
| `lint-check` | `bash workflow/scripts/lint-check.sh` | After code generation |
| `cleanup` | `bash workflow/scripts/cleanup-artifacts.sh` | After session |
| `allure-open` | `allure serve results/allure-results` | View test reports |

---

## 7. Workflow Comparison (Before/After)

### Before: Adding TC-042 (compress video)

```
Step                                    Time     Who
──────────────────────────────────────  ──────   ─────────
Open WORKFLOW.md and read it            2 min    User
Run preflight.sh manually               1 min    User
Paste analyst invocation into Chat      1 min    User
Read analyst output, save to file       2 min    User
Navigate app to compress screen         2 min    User
Paste architect invocation into Chat    1 min    User
Read architect output, save to file     2 min    User
Switch to Edits mode, paste coder inv.  1 min    User
Review generated code                   3 min    User
Run lint check manually                 1 min    User
Run test manually                       5 min    User (+ device time)
Paste failure into Chat (if failed)     2 min    User
Apply suggested fix manually            2 min    User
Re-run test                             5 min    User (+ device time)
Paste summarizer invocation             1 min    User
Run cleanup                             1 min    User
──────────────────────────────────────  ──────   ─────────
TOTAL (1 failure iteration)             ~32 min  User active: ~22 min
```

### After: Adding TC-042 (compress video)

```
Step                                    Time     Who
──────────────────────────────────────  ──────   ─────────
Open Agent Mode, paste pipeline-agent   1 min    User
+ description + case ID + platform
                                        ~20 min  Agent (automated)
Review agent output and approve         2 min    User
──────────────────────────────────────  ──────   ─────────
TOTAL                                   ~23 min  User active: ~3 min
```

---

## 8. Action Steps to Implement

1. **Create `workflow/agents/pipeline-agent.md`** (done — see file)
2. **Update `.github/copilot-instructions.md`** with Agent Mode instructions (done)
3. **Create `.vscode/tasks.json`** with shortcuts (done)
4. **Ensure `.vscode/mcp.json` is configured** for your Appium MCP server
5. **Test**: Open VS Code Copilot Chat → switch to Agent tab → paste the pipeline trigger
6. **Iterate**: After first real run, update `pipeline-agent.md` based on what the agent
   misunderstood or skipped

---

## 9. Risks & Mitigations

| Risk | Likelihood | Mitigation |
|---|---|---|
| Agent generates invalid locators (no MCP running) | Medium | Preflight warns if `.vscode/mcp.json` missing; architect.md falls back to design without verification |
| Agent loops infinitely on persistent failures | Low | Hard limit of 5 runner iterations; agent stops and reports |
| Agent modifies wrong files | Low | Coder is explicitly told which files to touch; design.md scopes the edit |
| Agent ignores coding-rules.md | Medium | pipeline-agent.md explicitly instructs agent to read coding-rules.md before coding |
| VS Code Agent Mode not available | Low | Requires VS Code + GitHub Copilot Chat ≥ 0.22; check Help → About |

---

*Proposal created: 2026-05-08*
*Target: VS Code + GitHub Copilot Chat (Agent Mode) + Appium MCP server*

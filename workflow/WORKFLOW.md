# AI Cleaner — AI Agent Pipeline Workflow

> How to use the 6-agent + preflight test generation system with GitHub Copilot

---

## Quick Reference

| Step | Agent | Copilot Invocation |
|------|-------|--------------------|
| Auto | **pipeline-agent** | `#file:workflow/agents/pipeline-agent.md @workspace` (runs Steps 0–5 autonomously) |
| 0 | Preflight | `bash workflow/scripts/preflight.sh` (terminal) |
| 1 | analyst | `#file:workflow/agents/test-analyst.md @workspace` |
| 2 | architect | `#file:workflow/agents/test-architect.md #file:workflow/tmp/tc_{case_id}_requirement.md #file:workflow/docs/coding-rules.md @workspace` |
| 3 | coder | `#file:workflow/agents/test-coder.md #file:workflow/tmp/tc_{case_id}_requirement.md #file:workflow/tmp/tc_{case_id}_design.md #file:workflow/docs/coding-rules.md @workspace` (Edits mode) |
| 4 | runner | `bash workflow/scripts/test-quick.sh ...` → if fail: `#file:workflow/agents/test-runner.md @workspace` |
| 5 | summarizer | `#file:workflow/agents/test-summarizer.md #file:workflow/tmp/tc_{case_id}_*.md @workspace` |

---

## Prerequisites

### Install dependencies (one-time)

```bash
pip install -r requirements.txt
```

### Start Appium server

```bash
# Start Appium using your preferred method (example):
# appium --address 127.0.0.1 --port 4723
# Verify: curl http://127.0.0.1:4723/status
```

### Start iOS XCUITest tunnel (real device iOS 18+)

```bash
# If you use an iOS 18+ real-device tunnel, start it here (project-specific).
```

### Run preflight check

```bash
bash workflow/scripts/preflight.sh
```

---

## Step-by-Step Workflow

### Step 0: Preflight

```bash
bash workflow/scripts/preflight.sh
```

Fix all **errors** before proceeding. Warnings are acceptable but noted.

---

### Step 1: Requirements Analysis (test-analyst)

In VS Code, open **Copilot Chat** (`Ctrl+Shift+I` / `Cmd+Shift+I`).

Type:

```
#file:workflow/agents/test-analyst.md @workspace

I need to add a test for the following:

[Paste your test case description, acceptance criteria, or screenshot description here]

Platform: iOS / Android / Both
```

**What analyst produces**:
- Structured requirement breakdown
- Atomic units (each verifiable independently)
- Clarifying questions if needed

**Save the output** to:

```
workflow/tmp/tc_{case_id}_requirement.md
```

Example: `workflow/tmp/tc_001_requirement.md`

---

### Step 2: Architecture Design (test-architect)

Make sure the app is running on device (so MCP can verify locators).

In Copilot Chat:

```
#file:workflow/agents/test-architect.md
#file:workflow/tmp/tc_{case_id}_requirement.md
#file:workflow/docs/coding-rules.md
@workspace

Please design the test implementation. Verify all new locators using MCP Appium.
```

**What architect produces**:
- MCP-verified locators table
- New/updated Page Object method signatures
- Test file structure
- Which skills to reuse

**Save the output** to:

```
workflow/tmp/tc_{case_id}_design.md
```

> **Tip**: Check `workflow/skills/` first — if the test involves onboarding, paywall, or
> permissions, the skill template covers most of the work already.

---

### Step 3: Code Generation (test-coder)

Switch to **Copilot Edits mode** (`Ctrl+Shift+I` → Edits tab) for direct file modification.

```
#file:workflow/agents/test-coder.md
#file:workflow/tmp/tc_{case_id}_requirement.md
#file:workflow/tmp/tc_{case_id}_design.md
#file:workflow/docs/coding-rules.md
@workspace

Please generate the test code. Create or update:
- pages/{platform}/{feature}_page.py
- tests/{platform}/test_{feature}.py
```

**After code is generated**, run checks:

```bash
# Syntax check
python -m py_compile pages/{platform}/{feature}_page.py
python -m py_compile tests/{platform}/test_{feature}.py

# Lint check (forbidden patterns)
bash workflow/scripts/lint-check.sh pages/{platform}/{feature}_page.py
bash workflow/scripts/lint-check.sh tests/{platform}/test_{feature}.py
```

Fix any errors before proceeding to runner.

---

### Step 4: Test Execution (test-runner)

**Run the test**:

```bash
bash workflow/scripts/test-quick.sh tests/{platform}/test_{feature}.py {test_function} {platform}

# Examples:
bash workflow/scripts/test-quick.sh tests/ios/test_compress.py test_compress_video_entry ios
bash workflow/scripts/test-quick.sh tests/android/test_smoke.py test_smoke_full_first_launch_flow android
```

**If PASSED**: proceed to Step 5.

**If FAILED**: paste the output into Copilot Chat:

```
#file:workflow/agents/test-runner.md
#file:workflow/tmp/tc_{case_id}_design.md
@workspace

The test failed. Here is the full output:

[paste pytest output + traceback here]

Please classify the failure type and suggest the fix.
```

Apply the suggested fix, then re-run. Repeat up to **5 times**.

**Escalation rules** (runner will tell you):
- Locator wrong in design → re-run Step 2 (architect) with run report
- Requirements misunderstood → re-run Step 1 (analyst) with run report
- Environment issue → fix manually (see runner output)

**Save run report** to: `workflow/tmp/tc_{case_id}_run_report.md`

---

### Step 5: Knowledge Extraction (test-summarizer)

In Copilot Chat:

```
#file:workflow/agents/test-summarizer.md
#file:workflow/tmp/tc_{case_id}_requirement.md
#file:workflow/tmp/tc_{case_id}_design.md
#file:workflow/tmp/tc_{case_id}_run_report.md
#file:.github/copilot-instructions.md
@workspace

Please extract learnings from this completed test case and update the knowledge base.
```

Summarizer will update:
- `.github/copilot-instructions.md` — global patterns
- `workflow/docs/coding-rules.md` — new rules discovered
- `workflow/skills/*.md` — reusable templates
- `workflow/agents/*.md` — if an agent made systematic errors

---

### Cleanup

```bash
# Clean artifacts for specific case
bash workflow/scripts/cleanup-artifacts.sh TC-001

# Clean all artifacts
bash workflow/scripts/cleanup-artifacts.sh
```

---

## Artifact Files

All agent intermediate files live in `workflow/tmp/`:

```
workflow/tmp/
├── tc_{case_id}_requirement.md    ← Step 1 output (analyst)
├── tc_{case_id}_design.md         ← Step 2 output (architect)
├── tc_{case_id}_run_report.md     ← Step 4 output (runner)
└── failures/
    └── test_{name}_{timestamp}.png  ← Auto-saved screenshots on failure
```

These files are **within the workspace**, so you can reference them with `#file:` in Copilot Chat.

> **Note**: Add `workflow/tmp/` (or at least `workflow/tmp/*.md` and `workflow/tmp/failures/*.png`) to `.gitignore` to avoid committing artifacts.

---

## Tips for Using Copilot Effectively

### Use `#file:` for context

Always include relevant files when invoking an agent:
```
#file:workflow/agents/test-coder.md
#file:workflow/tmp/tc_001_design.md
#file:pages/ios/onboarding_page.py   ← include the file being extended
@workspace
```

### Use Edits mode for code changes

For coder and runner agents, switch to Copilot Edits (agent mode) so changes are
applied directly to files instead of showing in chat.

### Check skills first

Before invoking architect for common flows, check if a skill covers it:
- `workflow/skills/onboarding-flow.md` — first launch flow
- `workflow/skills/paywall-handling.md` — paywall close
- `workflow/skills/permission-handling.md` — system permission dialogs
- `workflow/skills/analysis-timing.md` — photo analysis benchmark

### Keep design.md concise

If the design plan is > 100 lines, the architect is over-specifying. Ask it to
resolve uncertainty via MCP and condense the plan.

---

## Common Commands

```bash
# Start everything
# Start Appium using your preferred method, then verify:
# curl http://127.0.0.1:4723/status

# Preflight
bash workflow/scripts/preflight.sh

# Run a single test
bash workflow/scripts/test-quick.sh tests/ios/test_smoke.py test_smoke_full_first_launch_flow ios

# Lint check
bash workflow/scripts/lint-check.sh tests/ios/test_compress.py

# Cleanup
bash workflow/scripts/cleanup-artifacts.sh TC-001

# Run full suite
python -m pytest tests/ios/ -m smoke -v
python -m pytest tests/android/ -m smoke -v
python -m pytest tests/ -m benchmark -v
```

---

## Directory Structure (`workflow/`)

```
workflow/
├── agents/
│   ├── pipeline-agent.md     # Autonomous orchestrator (Steps 0–5 in one prompt)
│   ├── add-test.md           # Manual orchestration guide (read this for step-by-step)
│   ├── test-analyst.md       # Step 1: requirements analysis
│   ├── test-architect.md     # Step 2: design + MCP locator verification
│   ├── test-coder.md         # Step 3: Python code generation
│   ├── test-runner.md        # Step 4: execution + failure fix
│   └── test-summarizer.md    # Step 5: knowledge extraction
├── skills/
│   ├── onboarding-flow.md    # iOS/Android onboarding code template
│   ├── paywall-handling.md   # Paywall close strategies
│   ├── permission-handling.md # System permission dialog handling
│   └── analysis-timing.md   # Photo analysis benchmark template
├── scripts/
│   ├── preflight.sh          # Environment check (run before pipeline)
│   ├── test-quick.sh         # Fast single-test runner
│   ├── lint-check.sh         # Forbidden pattern detector
│   └── cleanup-artifacts.sh  # Remove tmp/ artifacts after session
├── docs/
│   └── coding-rules.md       # Python/Appium coding standards
├── tmp/
│   └── (artifact files — gitignored)
└── WORKFLOW.md               # This file (you are here)
```

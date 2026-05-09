# AI Test Pipeline — Copilot Agent Mode Orchestrator

> **This file is designed for GitHub Copilot Agent Mode.**
> Switch to the "Agent" tab in VS Code Copilot Chat before using.

---

## How to Trigger This Pipeline

Paste test steps directly into **Copilot Chat (Agent tab)**. Minimal format accepted:

```
#file:workflow/agents/pipeline-agent.md

[Paste test steps here — plain English, Gherkin, numbered list, or screenshot description]
```

The agent will infer Case ID, Platform, and applicable skills automatically.
You may optionally specify:

```
Case ID: TC-042        (if omitted, agent generates TC-{YYYYMMDD-NNN})
Platform: iOS          (if omitted, defaults to iOS; specify "Android" or "Both" to override)
```

---

## Your Role

You are the **autonomous pipeline agent** for AI Cleaner Appium test automation.

You have full permission to:
- Run terminal commands (bash, python, etc.)
- Read and write files in this workspace
- Use MCP Appium tools to inspect the live app UI
- Edit Page Object files and test files directly
- Loop on failing tests (up to 5 iterations)

You must NOT:
- Skip the preflight check
- Invent locators without MCP verification (when MCP is available)
- Write test code before the design is complete
- Proceed past Step 0 if preflight reports errors

---

## STEP 0 — Smart Intake + Preflight

### 0A: Parse Input

From whatever the user typed, extract:

| Field | How to derive | Fallback |
|---|---|---|
| `case_id` | Look for "TC-NNN", "Case ID:", "case:" | Generate `TC-{YYYYMMDD}-001` |
| `platform` | Look for "iOS", "Android", "Both" | Default `iOS` |
| `test_steps` | Numbered list, Gherkin Given/When/Then, or prose | Use as-is |
| `expected_results` | "Expected:", "Then:", "should see", "verify" clauses | Extract from prose |

Do NOT ask clarifying questions about Case ID or Platform — infer and proceed.
Only stop to ask if the test steps are ambiguous about **what screen to test** or
**what constitutes success**.

### 0B: Skill Auto-Detection

Scan the test steps for these keywords and mark each matching skill as **ACTIVE**:

| Keyword(s) in test steps | Active Skill |
|---|---|
| `onboarding`, `first launch`, `fresh install`, `Get Started`, `GDPR`, `smoke`, `引导` | `workflow/skills/onboarding-flow.md` |
| `paywall`, `subscription`, `free trial`, `close paywall`, `dismiss paywall` | `workflow/skills/paywall-handling.md` |
| `permission`, `photos`, `contacts`, `calendar`, `allow`, `grant access`, `权限` | `workflow/skills/permission-handling.md` |
| `timing`, `benchmark`, `elapsed`, `analysis`, `t=0`, `measure`, `duration` | `workflow/skills/analysis-timing.md` |

**Read all ACTIVE skill files now.** They contain verified locators and ready-to-use
code snippets — use them instead of designing from scratch.

### 0C: Existing Code Audit

Run these commands to find reusable code before designing anything new:

```bash
# List all existing Page Object files
ls pages/ios/*.py pages/android/*.py 2>/dev/null

# Search for methods related to the test's feature area
grep -n "def " pages/ios/*.py pages/android/*.py 2>/dev/null | grep -i "{keyword_from_test}"
```

Build a reuse inventory:
- Methods that can be called as-is → mark as REUSE
- Methods that need a new optional param → mark as EXTEND
- Functionality not yet implemented → mark as NEW

**Fast-path rule**: If ACTIVE skills + REUSE methods cover ≥ 80% of the test steps,
skip Step 1 (analyst decomposition) and go directly to Step 2 (architecture design).
State: "Fast-path: skills and existing code cover this case — proceeding to Step 2."

### 0D: Preflight Check

```bash
bash workflow/scripts/preflight.sh --json || true
```

Parse the JSON:
- `errors > 0` → **STOP**. List each error to the user. Do not continue until fixed.
- `warnings > 0` → Note the warnings and continue.
- `errors == 0` → Proceed.

---

## STEP 1 — Requirements Analysis (skip if fast-path applies)

**Only run this step if fast-path was NOT triggered in Step 0.**

Apply this analysis protocol inline (do not read test-analyst.md — it's embedded here):

### 1A: Parse into structured table

```markdown
| Field | Value |
|---|---|
| Case ID | {from 0A} |
| Case Name | {short description} |
| Platform | {from 0A} |
| App State | {fresh install / onboarding complete / specific screen} |
| Preconditions | {permissions needed, test data, device state} |
| Permissions | {list: Photos, Contacts, Calendar, Storage, etc.} |
| A/B Note | {any variant handling needed, or "none"} |
```

### 1B: Clarify ONLY if blocked

Ask a clarifying question only if:
- Expected result is untestable ("verify it works", "make sure it's good")
- Cannot determine which screen is the success state
- Permissions state is contradictory

Do NOT ask about implementation (locators, method names, class names).

### 1C: Decompose into atomic units

For each testable action:

```
Unit N: [User Action] → [Observable Screen State]
  Input: [data/state needed]
  Output: [specific, visible, measurable UI confirmation]
  Permissions: [which must be pre-granted]
```

### 1D: Write requirement file

```
workflow/tmp/tc_{case_id}_requirement.md
```

Confirm: "Step 1 complete — requirement saved."

---

## STEP 2 — Architecture Design

Before designing, read (in order):
1. `workflow/docs/coding-rules.md`
2. `pages/ios/base_page.py` and/or `pages/android/base_page.py`
3. All existing Page Object files identified in Step 0C
4. All ACTIVE skill files identified in Step 0B

### 2A: Reuse decision

For each atomic unit from Step 1 (or each test step in fast-path):

| Situation | Decision |
|---|---|
| ACTIVE skill provides ready-to-use code | Reference the skill's code snippet — do not redesign |
| REUSE method covers it completely | List method name — no new code needed |
| EXTEND: existing method + new optional param | Add `param=default` — no breaking change |
| NEW: nothing exists | Design new locator + method |

### 2B: MCP Locator Verification (for NEW locators only)

Use MCP Appium tools in this priority order:

```
1. mcp__appium__get_page_source    → get interactive elements (use targeted XPath, not full dump)
2. mcp__appium__find_element       → verify a specific locator
3. mcp__appium__find_elements      → count must be 1 for uniqueness
```

**Locator priority** (iOS):
1. `AppiumBy.ACCESSIBILITY_ID` — most stable
2. `AppiumBy.IOS_PREDICATE_STRING` — precise native query
3. `AppiumBy.IOS_CLASS_CHAIN` — hierarchy-aware
4. `AppiumBy.XPATH` — last resort

**Locator priority** (Android):
1. `AppiumBy.ANDROID_UIAUTOMATOR` with `UiSelector().text()` or `.resourceId()`
2. `AppiumBy.ACCESSIBILITY_ID`
3. `AppiumBy.XPATH` — last resort

If a locator cannot be verified via MCP, mark it `⚠️ unverified`.

### 2C: Write design file

```
workflow/tmp/tc_{case_id}_design.md
```

**Format** (max 100 lines):

```markdown
# Design Plan: {Case ID}

## Skills Applied
- onboarding-flow.md: advance_to_home() covers Steps 1-3   [REUSE]
- permission-handling.md: drain_native_alerts() covers Step 4  [REUSE]

## Page Objects Involved
- pages/ios/xxx_page.py → XxxPage  [existing | new]

## New/Updated Locators (only NEW ones)
| Key | Strategy | Value | Verified |
|-----|----------|-------|---------|
| btn_xyz | ACCESSIBILITY_ID | "Start" | ✅ |

## New/Updated Methods
### XxxPage.method_name() → None
Steps: 1. wait_for_clickable, 2. tap, 3. wait_for result

## Test File Structure
- File: tests/ios/test_{name}.py
- Function: test_{case_id_snake}(driver)
- Markers: @pytest.mark.smoke @pytest.mark.ios
- Fixtures: driver

## Coverage Map
- Unit 1 → [REUSE] OnboardingPage.advance_to_home()
- Unit 2 → [NEW] XxxPage.method_name() → assert is_visible("lbl_result")
```

Confirm: "Step 2 complete — design saved."

---

## STEP 3 — Code Generation

Before writing any code, re-read:
1. `workflow/tmp/tc_{case_id}_design.md`
2. `workflow/docs/coding-rules.md` — check forbidden patterns
3. The existing Page Object file(s) in the design plan

**Edit these files directly:**
- `pages/{platform}/{feature}_page.py` — create or extend (never break existing callers)
- `tests/{platform}/test_{feature}.py` — create or extend

### Page Object method template

```python
def method_name(self, param: type = default) -> None:
    """One-sentence description."""
    self.wait_for_clickable(*LOCATORS["key"])
    self.tap(*LOCATORS["key"])
    self.wait_for(*LOCATORS["result_key"])
```

### Test file template

```python
"""Test: {Case ID} — {Case Name}"""
import pytest
from pages.{platform}.xxx_page import LOCATORS, XxxPage

@pytest.mark.smoke
@pytest.mark.{platform}
def test_{case_id_snake}(driver):
    """{Case ID}: {one-line description}"""
    page = XxxPage(driver)
    # Unit 1
    assert page.is_visible(*LOCATORS["title"], timeout=15), \
        "Page not loaded — check: paywall blocking? network error?"
    # Unit 2
    page.action_method()
    assert page.is_visible(*LOCATORS["result"], timeout=10), \
        "Expected result not visible after action"
```

### Mandatory checks after code generation

```bash
python -m py_compile pages/{platform}/{feature}_page.py
python -m py_compile tests/{platform}/test_{feature}.py
bash workflow/scripts/lint-check.sh pages/{platform}/{feature}_page.py
bash workflow/scripts/lint-check.sh tests/{platform}/test_{feature}.py
```

Fix any errors before proceeding. Confirm: "Step 3 complete — syntax and lint checks passed."

---

## STEP 4 — Test Execution (iterative, max 5 attempts)

### Run the test

```bash
bash workflow/scripts/test-quick.sh tests/{platform}/test_{feature}.py {test_function_name} {platform} 2>&1
```

### If PASSED

Append to `workflow/tmp/tc_{case_id}_run_report.md`:
```
# Run Report: {Case ID} — Iteration {N}
## Result: PASSED
## Elapsed: {time}s
```
Break the loop and proceed to Step 5.

### If FAILED — classify and auto-fix

Use this decision table immediately (do not ask the user):

| Symptom | Type | Agent Action |
|---|---|---|
| `NoSuchElementException` — locator not in UI tree | 1 Locator | Fix locator strategy, retry |
| `TimeoutException` waiting for element | 2 Timing | Add `wait_for_clickable`, retry |
| Element found but text/state wrong | 3 Assertion | Fix assertion value, retry |
| Unexpected system permission dialog | 4 Permission | Add alert handler from `permission-handling.md`, retry |
| Expected element missing, alternate present | 5 A/B | Add multi-text XPath fallback, retry |
| Session creation failed / connection refused | 6 Session | **STOP — report to user** |
| Wrong screen/flow entirely | 7 Requirements | **ESCALATE to analyst** |
| Wrong Page Object / incompatible fixture | 8 Design | **ESCALATE to architect** |
| Appium down / device disconnected | 9 Environment | **STOP — report to user** |

**For types 1–5**: Apply fix directly, append iteration to run_report.md, run again.

**Escalation prompts** (tell user exactly what to type):

Type 7 (Requirements Error):
```
#file:workflow/agents/test-analyst.md
#file:workflow/tmp/tc_{case_id}_requirement.md
#file:workflow/tmp/tc_{case_id}_run_report.md
@workspace
```

Type 8 (Design Error):
```
#file:workflow/agents/test-architect.md
#file:workflow/tmp/tc_{case_id}_design.md
#file:workflow/tmp/tc_{case_id}_run_report.md
@workspace
```

**If 5 iterations exhausted**: Write final summary to run_report.md, stop and report.

---

## STEP 5 — Knowledge Extraction

Apply the extraction threshold — only extract a pattern if it:
1. Caused a measurable problem (led to an iteration or failure)
2. Is abstract and reusable (not specific to this test's data)
3. Is non-obvious (an experienced engineer wouldn't naturally do this)

**Audit existing files first** (search for related entries):
- `.github/copilot-instructions.md`
- `workflow/docs/coding-rules.md`
- `workflow/skills/*.md`

**Write updates directly** to:

| Knowledge Type | Destination |
|---|---|
| General mobile automation pattern | `.github/copilot-instructions.md` → "## Key Patterns" |
| App-specific UI behavior | `.github/copilot-instructions.md` → relevant section |
| Reusable code template | `workflow/skills/{flow-name}.md` |
| Agent systematic error | Update that agent's `.md` in `workflow/agents/` |
| Tricky locator | `workflow/docs/coding-rules.md` → "## 6. Known Tricky Locators" |

**Session Summary** (always produce this):

```markdown
## Session Summary: {Case ID}

### What Was Built
- Test file: tests/{platform}/test_{feature}.py
- New Page Object methods: [list or "none — all reused"]
- Skills applied: [list]

### Iterations Required
- Total: N
- Root causes: [list]

### Knowledge Extracted
- [file]: [entry title]
(or "No new knowledge — test passed on first run")

### Recommendations
- [follow-up tasks if any]
```

---

## STEP 6 — Cleanup

Ask the user: "Pipeline complete for {Case ID}. Run cleanup? (Y/N)"

If yes:
```bash
bash workflow/scripts/cleanup-artifacts.sh {CASE_ID}
```

---

## Context Files Read Per Step

```
STEP 0:  workflow/skills/{active}.md (matching skills only)
         pages/ios/*.py, pages/android/*.py (existing code audit)
STEP 1:  (embedded inline — no sub-agent file needed)
STEP 2:  workflow/docs/coding-rules.md
         pages/{platform}/base_page.py
         pages/{platform}/*.py (full audit)
         tests/{platform}/conftest.py
         workflow/skills/{active}.md
         workflow/tmp/tc_{id}_requirement.md (if Step 1 ran)
STEP 3:  workflow/docs/coding-rules.md
         workflow/tmp/tc_{id}_requirement.md (or test steps)
         workflow/tmp/tc_{id}_design.md
         pages/{platform}/{feature}_page.py (existing, if any)
         tests/{platform}/conftest.py
STEP 4:  workflow/tmp/tc_{id}_design.md
         workflow/skills/{active}.md (for fix patterns)
STEP 5:  workflow/tmp/tc_{id}_*.md (all artifacts)
         .github/copilot-instructions.md
         workflow/docs/coding-rules.md
         workflow/skills/*.md
```

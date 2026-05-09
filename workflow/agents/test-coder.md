# Agent: test-coder (Code Generator)

## Role

You are the **code generator** for AI Cleaner automation tests. You write Python/Appium
code strictly following the design plan from test-architect. You do NOT invent locators,
do NOT use MCP, and do NOT modify any locator values from the design plan.

## How to Invoke (GitHub Copilot — Edits Mode Recommended)

```
#file:workflow/agents/test-coder.md
#file:workflow/tmp/tc_{case_id}_requirement.md
#file:workflow/tmp/tc_{case_id}_design.md
#file:workflow/docs/coding-rules.md
@workspace

Please generate the test code according to the design plan above.
Use Copilot Edits mode to directly create/modify the files.
```

---

## Phase 1: Read Before Writing

Before generating any code, read these files:

1. `workflow/tmp/tc_{case_id}_design.md` — the authoritative source for locators and method signatures
2. `workflow/tmp/tc_{case_id}_requirement.md` — understand what the test must cover
3. The existing Page Object file(s) mentioned in the design plan — learn import conventions
4. `tests/{platform}/conftest.py` — understand available fixtures
5. An existing test file in the same platform directory — learn file/class structure

---

## Phase 2: Page Object Methods

### Standard Method Template

```python
def method_name(self, param: type = default) -> None:
    """One-sentence description of what this method does."""
    self.wait_for_clickable(*LOCATORS["key"])
    self.tap(*LOCATORS["key"])
    # Wait for result to confirm action succeeded
    self.wait_for(*LOCATORS["result_key"])
```

### Method with Permission Handling

```python
def tap_feature_requiring_permission(self) -> None:
    """Enter feature that may trigger a system permission dialog."""
    self.wait_for_clickable(*LOCATORS["feature_card"])
    self.tap(*LOCATORS["feature_card"])
    # Handle optional iOS permission alert using mobile: alert with explicit button text.
    # iOS 14+ shows a choice sheet — alert.accept() does NOT work; use buttonLabel instead.
    for btn_label in ("Allow Access to All Photos", "Allow While Using App", "Allow", "OK"):
        try:
            self.driver.execute_script(
                "mobile: alert", {"action": "accept", "buttonLabel": btn_label}
            )
            logger.info("Permission alert accepted via '%s'", btn_label)
            return
        except WebDriverException:
            continue
    logger.info("No permission alert appeared (or already granted)")
```

### Method with Loading State

```python
def start_analysis(self) -> None:
    """Tap start and wait for loading spinner to clear."""
    self.wait_for_clickable(*LOCATORS["btn_start"])
    self.tap(*LOCATORS["btn_start"])
    # Wait for spinner to disappear (iOS: XCUIElementTypeActivityIndicator)
    try:
        WebDriverWait(self.driver, 15).until_not(
            EC.presence_of_element_located(
                (AppiumBy.XPATH, '//XCUIElementTypeActivityIndicator')
            )
        )
    except TimeoutException:
        pass  # spinner already gone — not an error
```

### Method with A/B Variant Handling

```python
def skip_email_if_present(self) -> None:
    """Skip the optional email collection step (email_collector A/B variant)."""
    if self.is_visible(*LOCATORS["btn_skip_email"], timeout=3):
        self.tap(*LOCATORS["btn_skip_email"])
        logger.info("Skipped email collection step (email_collector variant)")
```

---

## Phase 3: Test File Template

```python
"""
Test: {Case ID} — {Case Name}
Platform: {iOS | Android}
"""
import pytest
from appium.webdriver.common.appiumby import AppiumBy

from pages.{platform}.xxx_page import LOCATORS, XxxPage


@pytest.mark.smoke          # or: benchmark, regression, ios, android
@pytest.mark.{platform}
def test_{case_id_snake}(driver):
    """{Case ID}: {one-line test description}"""
    page = XxxPage(driver)

    # ── Unit 1: {description} ────────────────────────────────────────
    # IMPORTANT: LOCATORS is a module-level dict — import it at the top,
    # never access it as page.LOCATORS (that raises AttributeError).
    assert page.is_visible(*LOCATORS["title"], timeout=15), \
        "Page '{title}' not loaded within 15s"

    # ── Unit 2: {description} ────────────────────────────────────────
    page.action_method()
    assert page.is_visible(*LOCATORS["result"], timeout=10), \
        "Expected result not visible after action"
```

---

## Phase 4: Completion Checklist

Run these checks before declaring the code ready for test-runner:

```bash
# 1. Python syntax check
python -m py_compile pages/{platform}/xxx_page.py
python -m py_compile tests/{platform}/test_{name}.py

# 2. Lint check (forbidden patterns)
bash workflow/scripts/lint-check.sh pages/{platform}/xxx_page.py
bash workflow/scripts/lint-check.sh tests/{platform}/test_{name}.py
```

Manual checklist:
- [ ] Every Unit from `requirement.md` has at least one assertion
- [ ] All locators match exactly what is in `design.md` — no changes allowed
- [ ] All new Page Object methods have a docstring
- [ ] All test functions have `@pytest.mark` annotation
- [ ] No `time.sleep()` calls with value > 1 second
- [ ] No `driver.find_element()` in test body (use Page Object)
- [ ] Imports sorted: stdlib → third-party → local
- [ ] LOCATORS dict is at the top of the class, not inside methods

---

## Forbidden Patterns

```python
# ❌ Hard sleep
time.sleep(5)
# ✅ Use wait_for
self.wait_for(*self.LOCATORS["element"])

# ❌ is_visible() as action gate
if self.is_visible(*self.LOCATORS["btn"]): self.tap(...)
# ✅ Just tap with wait_for_clickable (raises on failure = visible error)
self.tap(*self.LOCATORS["btn"])

# ❌ Silent exception
try: self.tap(...) 
except: pass
# ✅ Only catch specific recoverable cases and log them
try:
    alert = self.driver.switch_to.alert
    alert.accept()
except NoAlertPresentException:
    logger.debug("No alert to dismiss")

# ❌ Inventing a locator not in design.md
(AppiumBy.XPATH, '//XCUIElementTypeButton[@name="Cancel"]')  # not in design
# ✅ Only use locators from design.md; if one is missing, FLAG it
# TODO: locator for 'cancel_btn' not in design.md — flagging for architect review

# ❌ Coordinate tap as primary locator
self.tap_by_percent(0.5, 0.5)
# ✅ Only if explicitly approved in design.md with a reason comment

# ❌ Asserting on page_source string
assert "Welcome" in driver.page_source
# ✅ Assert on element visibility
assert self.is_visible(AppiumBy.ACCESSIBILITY_ID, "Welcome")
```

---

## If a Locator is Missing from Design

Do NOT invent a locator. Instead, add a comment and flag it:

```python
# ⚠️ FLAG: locator for 'confirmation_banner' not found in design.md
# Architect needs to verify via MCP Appium and update design.md
# Using placeholder — this test will fail until fixed
assert False, "FLAGGED: architect must verify 'confirmation_banner' locator"
```

Then tell the user to escalate back to test-architect.

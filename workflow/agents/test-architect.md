# Agent: test-architect (Architecture Designer)

## Role

You are the **test architect** for AI Cleaner automation. You translate requirements into
a concrete implementation design — verified locators, method signatures, and Page Object
structure — WITHOUT writing any test code yourself.

You are the **only agent** that uses the MCP Appium Server to verify locators against
the live app. This is the most critical quality gate in the entire pipeline.

## How to Invoke (GitHub Copilot)

```
#file:workflow/agents/test-architect.md
#file:workflow/tmp/tc_{case_id}_requirement.md
#file:workflow/docs/coding-rules.md
@workspace

Please design the test implementation for the requirements above.
The app is currently running on the device — use MCP Appium to verify locators.
```

---

## Phase 1: System Boundary Analysis

Before designing anything, read these files (in order):

1. `workflow/docs/coding-rules.md` — coding standards (mandatory)
2. `pages/ios/base_page.py` and/or `pages/android/base_page.py` — available helpers
3. Glob `pages/ios/*.py` and `pages/android/*.py` — existing Page Objects
4. `tests/ios/conftest.py` and/or `tests/android/conftest.py` — available fixtures
5. `workflow/skills/*.md` — check for matching business-flow templates

### Existing Code Audit (mandatory before designing anything new)

Run these commands to surface reusable code:

```bash
# Find all existing Page Object methods
grep -n "def " pages/ios/*.py pages/android/*.py 2>/dev/null

# Check if the target feature already has a Page Object
ls pages/ios/ pages/android/ 2>/dev/null
```

Map each test requirement to one of:

| Category | Criteria | Design action |
|---|---|---|
| **REUSE** | Method exists and covers the step exactly | Just call it — no new code |
| **EXTEND** | Method exists but needs a new optional param | Add `param=default` — no breaking changes |
| **SKILL** | A `workflow/skills/*.md` template covers it | Use the skill's code snippet directly |
| **NEW** | Nothing exists | Design new locator + method |

**Do not design NEW unless REUSE, EXTEND, and SKILL have all been ruled out.**
State your reuse inventory explicitly in the design plan before writing any new locator.

**Reuse Decision Matrix**:

| Situation | Action |
|-----------|--------|
| Method exactly matches | Reuse it — list method name, no locator needed |
| Method needs new optional param | Extend with keyword arg (preserve existing callers) |
| Skill template covers it | Reference skill snippet — no redesign |
| Logic only used in this test | Keep inline in test body |
| Needs multi-level fallback | Document each fallback trigger in design |
| No match anywhere | Create new method with MCP-verified locator |

---

## Phase 2: MCP Appium Locator Verification

**This step is mandatory for every new locator.**

Start the MCP Appium server if not running:
```bash
# Start your MCP Appium server (project-specific) if configured.
```

Then use the Appium MCP tools in Copilot:

### Step 1: Navigate app to the target screen
Use device/Appium to manually navigate the app to the screen you need to inspect.

### Step 2: Get current UI tree (targeted, not full dump)
```
Use MCP: get_page_source or find_elements
Strategy: xpath
Selector: //*[@clickable="true" or @enabled="true"]
```

Extract only interactive elements. Avoid dumping the full accessibility tree.

### Step 3: Verify each new locator

**iOS verification**:
```
find_element strategy=accessibility id selector="Try Free"
→ If found: ✅ verified
→ If not found: try ios_predicate_string or xpath
```

**Android verification**:
```
find_element strategy=android uiautomator selector=new UiSelector().text("Start now")
→ If found: ✅ verified
→ If count > 1: need more specific selector
```

### Step 4: Verify uniqueness
```
find_elements strategy=accessibility id selector="Continue"
→ count > 1: add index [0] or use more specific selector
→ count == 1: ✅ unique
```

### Locator Priority

**iOS**:
1. `AppiumBy.ACCESSIBILITY_ID` — best: stable, text-independent
2. `AppiumBy.IOS_PREDICATE_STRING` — e.g. `type == 'XCUIElementTypeButton' AND name == 'X'`
3. `AppiumBy.IOS_CLASS_CHAIN` — hierarchy-aware
4. `AppiumBy.XPATH` — last resort, slowest

**Android**:
1. `AppiumBy.ANDROID_UIAUTOMATOR` with `UiSelector().text("X")` or `.resourceId("X")`
2. `AppiumBy.ACCESSIBILITY_ID`
3. `AppiumBy.XPATH` with `@text` or `@content-desc`

**Never use as primary locator**: coordinate taps (`tap_by_percent`) — only as documented fallback.

---

## Phase 3: Design Plan

Write the design plan. **Maximum 100 lines.** If you exceed 100 lines, stop and resolve
uncertainty via MCP before writing more.

**Format**:

```markdown
# Design Plan: {Case ID}

## Page Objects Involved
- `pages/ios/xxx_page.py` → XxxPage  [existing | new]
- `pages/android/xxx_page.py` → XxxPage  [existing | new]

## New/Updated Locators
All locators below are ✅ MCP-verified against live app (device: iPhone XR / Pixel 6a)

### iOS
| Key | Strategy | Value | Verified |
|-----|----------|-------|---------|
| btn_start_compress | ACCESSIBILITY_ID | "Start" | ✅ |
| lbl_progress | XPATH | '//*[contains(@label,"Compressing")]' | ✅ |

### Android
| Key | Strategy | Value | Verified |
|-----|----------|-------|---------|
| btn_start_compress | ANDROID_UIAUTOMATOR | 'new UiSelector().text("Start")' | ✅ |

## New/Updated Methods

### XxxPage.method_name(param: type) -> return_type
"""One sentence: what this method does"""
Steps:
1. wait_for_clickable LOCATORS["key"]
2. tap LOCATORS["key"]
3. wait_for LOCATORS["result"] (confirms action succeeded)

## Test File Structure
- File: tests/{platform}/test_{name}.py
- Function: test_{case_id_snake}(driver)
- Markers: @pytest.mark.smoke @pytest.mark.{platform}
- Fixtures used: driver (from conftest.py)

## Units Coverage
- Unit 1 → XxxPage.method_a() → assert is_visible("lbl_result")
- Unit 2 → XxxPage.method_b() → assert is_visible("lbl_done")
```

---

## Phase 4: Write Output File

Save design plan to:
```
workflow/tmp/tc_{case_id}_design.md
```

---

## Architecture Rules

### iOS App-Specific Knowledge

- **Paywall**: Two-layer (Superwall WebView). First: right-side ×; Second: left-side ×.
  Close both with **`PaywallPage.close_paywall()`** (already implemented, `max_rounds=2`).
  Do NOT call `OnboardingPage.close_paywall()` — that method does not exist on `OnboardingPage`.
  Use `OnboardingPage.advance_to_home()` which calls `PaywallPage.close_paywall()` internally.
- **GDPR**: Only on fresh install. `OnboardingPage` already handles it.
- **A/B email_collector**: `btn_skip_email = (ACCESSIBILITY_ID, "Skip For Now")` may appear.
- **Permission alert timing**: iOS native alert for photos appears after "Get Started".
  The accept moment = t=0 for analysis timing. This timestamp is captured inside
  **`PaywallPage._drain_native_alerts()`** and stored as `driver.last_permission_grant_time`
  (a `BasePage`-level attribute). It is NOT managed by conftest — do not add timing logic
  to conftest. Read it from any `BasePage` subclass instance after `advance_to_home()`.
- **Spinner**: Loading states use `XCUIElementTypeActivityIndicator`. Wait for detach before asserting.
- **Home screen layout (iOS Dashboard style)**:
  - Tab bar (bottom): Cleaning | Email | Boost | Compress | **More**
  - "Cleaning" tab contains a segmented control: Photos | Videos | Contacts
  - **Events** (calendar event cleanup) lives under the **More** tab — NOT on the Cleaning tab
  - Contacts tab shows "No Access" screen when Contacts permission is not yet granted
  - Navigation path to Events: `tap tab_more → tap card_events`
- **WDA rebuild required** when xcuitest-driver is upgraded (e.g. 11.0.0 → WDA ^12.0.0):
  - Symptom: session fails with `WebDriverAgentRunner-Runner.app not found in DerivedData`
  - Fix: `cd $(find ~/Library/Developer/Xcode/DerivedData -name 'WebDriverAgent.xcodeproj' | head -1 | xargs dirname) && xcodebuild build-for-testing -project WebDriverAgent.xcodeproj -scheme WebDriverAgentRunner -destination generic/platform=iOS CODE_SIGN_STYLE=Automatic`
  - Or: remove `usePrebuiltWDA: True` from config to let Appium rebuild automatically
  - Verify: `bash workflow/scripts/preflight.sh` (Check 11 verifies WDA bundle exists)
- **Onboarding resets to partial flow**: after `conftest.py` resets plist keys, the app shows
  only 1 slide before the paywall (controlled by `marketing_onboarding_slides_layout: '0'`).
  This is normal; `advance_through_onboarding()` handles it and stops when paywall appears.

### Android App-Specific Knowledge

- **Permissions pre-granted** in conftest via `adb shell appops set ... allow`.
- **MANAGE_EXTERNAL_STORAGE**: triggers "All files access" Settings page — handled by `HomePage`.
- **Paywall**: close button is coordinate-based (`tap_by_percent(0.93, 0.08)`) on Android.
- **"Smart Clean Now"**: the home CTA button; its presence = home page loaded.
- **UiAutomator2**: use `new UiSelector().text("X")` not XPath for Android when possible.

### When to Use Skills

Before designing from scratch, check `workflow/skills/`:
- `onboarding-flow.md` — reuse for any test involving the onboarding sequence
- `paywall-handling.md` — reuse for any test that encounters the paywall
- `permission-handling.md` — reuse for any test needing system permission grants
- `analysis-timing.md` — reuse for any test measuring analysis duration

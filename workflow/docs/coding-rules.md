# AI Cleaner — Appium Automation Coding Rules

> Read by `test-architect` and `test-coder` agents before designing or generating code.

---

## 1. Project Conventions

### 1.1 File Structure

```
pages/
  ios/
    base_page.py           # BasePage — all iOS Page Objects inherit this
    home_page.py           # HomePage — tab bar, home screen actions
    onboarding_page.py     # OnboardingPage — GDPR + carousel slides
    paywall_page.py        # PaywallPage — paywall close + permission timing
    {feature}_page.py      # One file per additional feature/screen area
  android/
    base_page.py
    home_page.py
    onboarding_page.py
    paywall_page.py
    {feature}_page.py

tests/
  conftest.py              # Root-level: logging config + marker registration
  ios/
    conftest.py            # Session/function-scoped driver fixtures, GDPR reset
    test_{feature}.py      # One test file per feature area
  android/
    conftest.py
    test_{feature}.py

base_config.py             # Shared constants: APPIUM_URL, DEFAULT_WAIT, …
ios_config.py              # iOS capabilities, BUNDLE_ID, DEVICE_UDID
android_config.py          # Android capabilities, re-exports from base_config

utils/
  ios_device.py            # xcrun devicectl wrappers (install/uninstall/check)
  ios_permissions.py       # Settings photo-access automation
  testflight.py            # TestFlight install + "From the Developer" dismiss
  photo_upload.py          # adb photo/video seeding helpers
```

### 1.2 Naming Conventions

| Item | Convention | Example |
|------|-----------|---------|
| Page Object class | `PascalCase + Page` | `CompressPage`, `HomePage` |
| Test function | `test_{case_id_snake}` or `test_{feature}_{scenario}` | `test_tc_001_compress_video`, `test_compress_video_entry` |
| Page Object method | `snake_case` (verb-first) | `tap_compress_feature()`, `wait_for_analysis_complete()` |
| Locator key | `snake_case` with type prefix | `btn_start`, `lbl_title`, `tab_bar`, `card_photos` |

### 1.3 Imports Order

```python
# 1. Standard library
import time
import logging
from typing import Optional

# 2. Third-party
import pytest
from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

# 3. Local — iOS
from ios_config import DEFAULT_WAIT, LONG_WAIT, ANIMATION_WAIT
from pages.ios.base_page import BasePage

# 3. Local — Android
from android_config import DEFAULT_WAIT, LONG_WAIT, ANIMATION_WAIT
from pages.android.base_page import BasePage
```

---

## 2. Page Object Rules

### 2.1 LOCATORS Dictionary

All locators MUST be defined as a **module-level** `LOCATORS` dict (outside the
class), NOT inside methods or as a class attribute:

```python
from appium.webdriver.common.appiumby import AppiumBy

LOCATORS = {
    # ── Main screen ─────────────────────────────────────────────────────────
    "title":          (AppiumBy.ACCESSIBILITY_ID, "Compress"),
    "btn_start":      (AppiumBy.ACCESSIBILITY_ID, "Start Compression"),
    "progress_bar":   (AppiumBy.XPATH, '//*[contains(@label,"Compressing")]'),
    "lbl_done":       (AppiumBy.ACCESSIBILITY_ID, "Compression complete"),
}


class CompressPage(BasePage):
    ...
```

This allows test files to import locators independently from the page class:

```python
from pages.ios.compress_page import LOCATORS as COMPRESS_LOCATORS, CompressPage

by, loc = COMPRESS_LOCATORS["lbl_done"]
assert page.is_visible(by, loc, timeout=10)
```

> **IMPORTANT**: `LOCATORS` is a **module-level variable**, not a class attribute.
> Never use `page.LOCATORS["key"]` — always import the dict at the top of the file.
> ```python
> # ✅ Correct
> from pages.ios.compress_page import LOCATORS, CompressPage
> assert page.is_visible(*LOCATORS["lbl_done"], timeout=10)
>
> # ❌ Wrong — LOCATORS is not a class attribute; raises AttributeError
> assert page.is_visible(*page.LOCATORS["lbl_done"], timeout=10)
> ```

Group locators by screen section with comments.

### 2.2 Method Structure

```python
def method_name(self, param: type = default) -> return_type:
    """One-sentence description of what this method does."""
    # 1. Wait for element to be ready
    self.wait_for_clickable(*LOCATORS["btn"])
    # 2. Perform action
    self.tap(*LOCATORS["btn"])
    # 3. Confirm outcome (do NOT skip this — it's the implicit assertion)
    self.wait_for(*LOCATORS["result"])
```

### 2.3 BasePage Available Methods

```python
# Waiting
self.wait_for(by, locator, timeout=DEFAULT_WAIT)          # returns element
self.wait_for_clickable(by, locator, timeout=DEFAULT_WAIT) # returns element
self.is_visible(by, locator, timeout=3) -> bool            # non-blocking

# Actions
self.tap(by, locator, timeout=DEFAULT_WAIT)
self.swipe_left()

# Android only
self.tap_by_percent(x_pct, y_pct)  # ONLY as documented fallback
```

### 2.4 Locator Fallback Documentation

When using fallback locators, document the reason:

```python
def close_paywall(self) -> bool:
    """Close paywall. Returns True if closed."""
    # Strategy 1: accessibility ID (fast, works on most builds)
    if self.is_visible(AppiumBy.ACCESSIBILITY_ID, "ic CloseSmall", timeout=5):
        self.tap(AppiumBy.ACCESSIBILITY_ID, "ic CloseSmall")
        return True

    # Strategy 2: coordinate fallback (Superwall WebView, button has no stable ID)
    # Device: iPhone XR (375pt width) — right-upper × is at ~86% width, ~8% height
    w = self.driver.get_window_size()["width"]
    h = self.driver.get_window_size()["height"]
    self.driver.execute_script("mobile: tap", {"x": int(w * 0.86), "y": int(h * 0.078)})
    return True
```

---

## 3. Test Rules

### 3.1 Required Markers

Every test function MUST have at least one `@pytest.mark`:

```python
@pytest.mark.smoke          # first-launch critical path
@pytest.mark.benchmark      # timing/performance measurement
@pytest.mark.regression     # non-smoke functional tests
@pytest.mark.ios            # iOS-only
@pytest.mark.android        # Android-only
@pytest.mark.both           # runs on both platforms
```

### 3.2 Test Structure

```python
@pytest.mark.smoke
@pytest.mark.ios
def test_feature_name(driver):
    """TC-XXX: One-line description of what this test validates."""
    from pages.ios.feature_page import LOCATORS, FeaturePage

    # ── Setup (if needed beyond fixture) ─────────────────────────────────
    page = FeaturePage(driver)

    # ── Unit 1: {description} ────────────────────────────────────────────
    assert page.is_visible(*LOCATORS["title"], timeout=15), \
        "Feature page 'title' not loaded. Possible: paywall blocking, network error."

    # ── Unit 2: {description} ────────────────────────────────────────────
    page.action()
    assert page.is_visible(*LOCATORS["result"], timeout=10), \
        "Expected 'result' not shown after action."
```

### 3.3 Assertion Messages

Always include a diagnostic message in assertions:

```python
# ✅ Helpful message
assert page.is_visible(*page.LOCATORS["tab_bar"], timeout=20), \
    "Home Tab Bar not visible — possible causes: paywall not closed, permission denied"

# ❌ No message
assert page.is_visible(*page.LOCATORS["tab_bar"])
```

---

## 4. Waiting Strategy

### 4.1 The Golden Rule

**Never use `time.sleep()` for more than 0.5 seconds.** Use explicit waits.

| Scenario | Correct Wait |
|----------|-------------|
| Wait for element to appear | `self.wait_for(by, locator, timeout)` |
| Wait for element to be tappable | `self.wait_for_clickable(by, locator, timeout)` |
| Check if element exists (non-blocking) | `self.is_visible(by, locator, timeout=2)` |
| Wait for loading spinner to clear | `WebDriverWait + until_not(presence_of_element)` |
| Wait for animation to settle | `time.sleep(0.5)` max |

### 4.2 Loading State Patterns

```python
# iOS: XCUIElementTypeActivityIndicator
try:
    WebDriverWait(self.driver, 15).until_not(
        EC.presence_of_element_located(
            (AppiumBy.XPATH, '//XCUIElementTypeActivityIndicator')
        )
    )
except TimeoutException:
    pass  # indicator already gone — not an error

# Android: ProgressBar
try:
    WebDriverWait(self.driver, 15).until_not(
        EC.presence_of_element_located(
            (AppiumBy.XPATH, '//android.widget.ProgressBar')
        )
    )
except TimeoutException:
    pass
```

### 4.3 Timeouts

```python
from base_config import DEFAULT_WAIT, LONG_WAIT, ANIMATION_WAIT
# DEFAULT_WAIT = 10s  — normal interactive elements
# LONG_WAIT    = 20s  — slow operations (network, file processing)
# ANIMATION_WAIT = 3s — waiting for animation to complete
```

---

## 5. Locator Strategy

### 5.1 iOS Priority

```python
# 1st choice — most stable
(AppiumBy.ACCESSIBILITY_ID, "Button Label")

# 2nd choice — precise native queries
(AppiumBy.IOS_PREDICATE_STRING, "type == 'XCUIElementTypeButton' AND name == 'X'")

# 3rd choice — hierarchy-aware
(AppiumBy.IOS_CLASS_CHAIN, '**/XCUIElementTypeButton[`name == "Close"`]')

# 4th choice (last resort — slowest, most fragile)
(AppiumBy.XPATH, '//XCUIElementTypeButton[@name="X"]')
```

### 5.2 Android Priority

```python
# 1st choice
(AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("Button Text")')
(AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().resourceId("ai.storage.cleaner.app:id/btn_start")')

# 2nd choice
(AppiumBy.ACCESSIBILITY_ID, "Button Label")

# 3rd choice (last resort)
(AppiumBy.XPATH, '//*[@text="Button Text"]')
(AppiumBy.XPATH, '//*[@content-desc="Button Label"]')
```

### 5.3 Multi-text Locator (for A/B variants or multi-language)

```python
# iOS
(AppiumBy.XPATH, '//*[@name="Continue" or @name="Start now" or @name="Get Started"]')

# Android
(AppiumBy.XPATH, '//*[@text="Continue" or @text="Start now" or @text="Get Started"]')
```

---

## 6. Known Tricky Locators

### iOS Paywall Close Button

The Superwall WebView renders the close button differently between builds.
Use `PaywallPage.close_paywall()` — do not rewrite this logic.

```python
# Verified strategies (in priority order):
# 1. accessibility id "ic CloseSmall"
# 2. unnamed XCUIElementTypeButton by position (right-upper or left-upper)
# 3. coordinate tap
```

### iOS Permission Alert (Full Photos Access)

iOS 14+ shows a choice sheet, not a simple alert:

```python
# ✅ Use specific button text (works on iOS 14+ choice sheets)
(AppiumBy.ACCESSIBILITY_ID, "Allow Access to All Photos")

# ✅ Use mobile: alert with explicit buttonLabel
driver.execute_script("mobile: alert", {"action": "accept", "buttonLabel": "Allow Access to All Photos"})

# ❌ alert.accept() fails on iOS 14+ choice sheets — only works for simple 2-button alerts
# EC.alert_is_present() + alert.accept()  ← do NOT use for photo permission
```

### Android "Continue" Button

The onboarding "Continue" CTA has different text across app versions:

```python
# ✅ Multi-text locator covers all variants
(AppiumBy.XPATH, '//*[@text="Continue" or @text="Start now" or @text="Get Started"]')
```

### iOS Compress Action Button — Dynamic Label
<!-- Added: 2026-05-08 from TC-COMPRESS-001 -->

The bottom action button label is **dynamic**: "Compress 2 Photos", "Compress 3 Videos", etc.
An exact-match locator (`@label='Compress'`) matches the navigation bar title and tab bar item instead.
Use `contains()` to target only the count-bearing button:

```python
# ✅ Correct — matches "Compress N Photos" / "Compress N Videos" exclusively
"btn_compress_action": (
    AppiumBy.XPATH,
    "//XCUIElementTypeButton["
    "  (contains(@label,'Compress') and contains(@label,'Photo'))"
    "  or (contains(@label,'Compress') and contains(@label,'Video'))"
    "  or @label='Start' or @name='Start'"
    "  or @label='Next'  or @name='Next'"
    "]",
),

# ❌ Wrong — @label='Compress' also matches the nav-bar title and tab bar item
"btn_compress_action": (AppiumBy.XPATH, "//*[@label='Compress'][self::XCUIElementTypeButton]"),
```

### iOS Collection Cell Tap — `mobile: tap` API Change
<!-- Added: 2026-05-08 from TC-COMPRESS-001 -->

Since appium-xcuitest-driver ≥ 7.x the `mobile: tap` script requires explicit `x` and `y`
parameters. Passing only `elementId` raises `BadParametersError`.
Always use `element.click()` as the primary strategy; fall back to centre-coordinate tap:

```python
# ✅ Correct — W3C click first, coordinate fallback second
try:
    cell.click()
except (WebDriverException, StaleElementReferenceException):
    loc = cell.location
    sz  = cell.size
    self.driver.execute_script("mobile: tap", {
        "x": int(loc["x"] + sz["width"] / 2),
        "y": int(loc["y"] + sz["height"] / 2),
    })

# ❌ Wrong — elementId-only raises BadParametersError on xcuitest-driver ≥ 7.x
self.driver.execute_script("mobile: tap", {"elementId": cell.id})
```

### iOS "More Tools" Feature Cards (Events, Contacts, Secret Space, Email Check)
<!-- Added: 2026-05-06 from TC-001 -->

These features are NOT on the main home screen. They live inside the **More Tools** screen,
reached by tapping the **"More"** bottom tab. The card elements are `XCUIElementTypeStaticText`
nodes (not buttons), but `ACCESSIBILITY_ID` taps still work via Appium's parent-container tap.

```python
# ✅ Always navigate via More tab first
LOCATORS["tab_more"] = (AppiumBy.ACCESSIBILITY_ID, "More")      # bottom tab button
LOCATORS["card_events"] = (AppiumBy.ACCESSIBILITY_ID, "Events") # XCUIElementTypeStaticText inside More Tools

# ❌ Do NOT try to find Events/Contacts/Secret Space on the home screen directly
# — they are not in the view hierarchy outside the More Tools screen
```

### iOS Home Screen "Manage Access" / "Grant Access" Button
<!-- Added: 2026-05-07 from TC-TIMING-002 -->

When the app has limited (not full) photo library access, a CTA button appears on the
home screen. Its `@label` varies across builds and iOS versions — use an XPath OR
pattern to cover all known variants. Do NOT use a single ACCESSIBILITY_ID.

```python
# ✅ XPath covers all known label variants
"btn_manage_access": (
    AppiumBy.XPATH,
    "//*[contains(@label,'Manage') and contains(@label,'ccess')"
    " or contains(@label,'Grant Access')]",
),

# ❌ Single ACCESSIBILITY_ID fails on builds with different label text
"btn_manage_access": (AppiumBy.ACCESSIBILITY_ID, "Manage access"),
```

### iOS Utility Functions with Timestamps — Unpack Return Tuples
<!-- Added: 2026-05-07 from TC-TIMING-002 -->

`_grant_full_photo_access_via_settings()` returns `(bool, float | None)`.
Always unpack both values; never use the result as a bare bool.

```python
# ✅ Correct — always unpack
tapped, t_zero = _grant_full_photo_access_via_settings(driver, bundle_id=BUNDLE_ID)

# ✅ Correct — when timestamp not needed
tapped, _ = _grant_full_photo_access_via_settings(driver, bundle_id=BUNDLE_ID)

# ❌ Wrong — treats tuple as bool, silently evaluates to True
if _grant_full_photo_access_via_settings(driver):
    ...
```

### iOS Video Section Grid — Checkbox State Detection
<!-- Added: 2026-05-08 from TC-20260508-002 -->

In the AI Cleaner Videos section grid and Preview carousel, the checkbox button's
**accessibility name is ALWAYS `'ic unselected'` regardless of visual state** (app
accessibility bug / design choice). Do NOT look for a separate `'ic selected'` element.

Use `get_attribute("selected")` to detect the state:

```python
# ✅ Correct — use selected attribute (verified 2026-05-08)
checkbox = cell.find_element(AppiumBy.ACCESSIBILITY_ID, "ic unselected")
is_selected = checkbox.get_attribute("selected") == "true"
# Before tap: selected='false', value=None,  traits='Button'
# After tap:  selected='true',  value='1',   traits='Selected,Button'

# ❌ Wrong — 'ic selected' element does not exist; find_element raises NoSuchElementException
cell.find_element(AppiumBy.ACCESSIBILITY_ID, "ic selected")
```

### iOS Video Preview Screen — Signal Locator
<!-- Added: 2026-05-08 from TC-20260508-002 -->

The Preview carousel screen (opened via `ic preview video` icon) has a "Select All"
button in the nav bar, but **`Select All` is also present on the section grid screen**
— do NOT use it as a unique signal to detect the preview screen.

Use the **"Start Swiping" button** instead — it only appears on the Preview screen:

```python
# ✅ Unique to Preview carousel screen
"preview_screen_signal": (AppiumBy.ACCESSIBILITY_ID, "Start Swiping"),

# ❌ Also present on section grid — not unique to preview
"preview_screen_signal": (
    AppiumBy.XPATH,
    "//XCUIElementTypeNavigationBar//*[@name='Select All']",
),
```

Key Preview screen layout (verified iPhone XR, iOS 18, 2026-05-08):
- `CollectionView[1]` (XPath 1-indexed, at y≈122, h≈501): large card carousel
- `CollectionView[2]` (XPath 1-indexed, at y≈633, h≈52): page-dot indicator strip
- Each carousel card has: `ic preview video` (top-left), `ic play` (center),
  `ic unselected` checkbox (bottom-right, `selected` attr = state indicator)

---

## 7. Forbidden Patterns

| Pattern | Why Forbidden | Fix |
|---------|--------------|-----|
| `time.sleep(N)` where N > 1 | Slows tests, fragile | Use `wait_for()` |
| `if self.is_visible(...): self.tap(...)` | Hides real failures | Just `self.tap(...)` with `wait_for_clickable` |
| `try: el.click() except: pass` | Swallows real errors | Catch specific exception, log it |
| `assert "text" in driver.page_source` | Slow, brittle | Use `is_visible(by, locator)` |
| `driver.find_element(...)` in test body | Breaks Page Object pattern | Put in Page Object method |
| Coordinate tap without `# fallback` comment | Unclear intent, breaks on different devices | Add comment explaining why + tested device |
| Locator inside a method (not in LOCATORS dict) | Hard to maintain | Move to class-level LOCATORS |

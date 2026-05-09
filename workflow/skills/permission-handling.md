# Skill: Permission Handling

## When to Use This Skill

Use this template when a test needs to handle **system permission dialogs** on iOS or Android.

Keywords: `permission`, `photos`, `contacts`, `calendar`, `allow`, `权限`,
`photo library`, `alert`, `authorize`, `appops`, `MANAGE_EXTERNAL_STORAGE`.

---

## Quick Use (pipeline-agent fast-path)

If this skill is ACTIVE and the test needs to handle a permission dialog, insert directly:

```python
# ── iOS: accept whatever permission alert appears (photos, contacts, calendar) ──
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

for btn_label in ("Allow Access to All Photos", "Allow While Using App", "Allow Full Access", "Allow", "OK"):
    try:
        driver.execute_script("mobile: alert", {"action": "accept", "buttonLabel": btn_label})
        break
    except Exception:
        continue
```

```python
# ── Android: permissions are pre-granted in conftest — no dialog expected ──────
# If a dialog still appears (edge case), tap "Allow":
try:
    btn = driver.find_element(AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("Allow")')
    btn.click()
except Exception:
    pass  # no dialog — expected
```

---

## iOS Permission Handling

### Permission Dialog Types

| Permission | Trigger | Dialog Text |
|------------|---------|-------------|
| Photo Library | `Get Started` tap / first photo access | "Allow Access to All Photos" / "Select Photos..." |
| Camera | First camera access | "Allow Camera Access" |
| Contacts | First contacts feature access | "Allow Access to Contacts" |
| Calendar | First calendar feature access | "Allow Access to Calendar" |

### Key Fact: Photo Permission = t=0 for Analysis Timing

The exact moment the user taps **"Allow Access to All Photos"** is the start time
(`t=0`) for TC-TIMING-001 analysis timing measurements.

For **TC-TIMING-002** ("Manage Access" flow), t=0 is instead the tap on the
"Manage Access" button on the home screen — NOT the initial permission accept.
See `workflow/skills/analysis-timing.md` for details on both scenarios.

### Denying Photo Permission to Force "Manage Access" State
<!-- Added: 2026-05-07 from TC-TIMING-002 -->

When a test requires "Manage Access" to appear on the home screen (i.e., the app is in
a limited photo-access state), use `OnboardingPage.tap_get_started_skip_photo_permission()`.
This method taps "Get Started" then dismisses the permission alert with `"Don't Allow"`.

```python
# ✅ Correct — leaves app in limited-access state so "Manage Access" appears
onboarding.tap_get_started_skip_photo_permission()

# ❌ Wrong — grants full access; "Manage Access" will NOT appear on home screen
onboarding._handle_get_started_if_present()   # calls alert.accept() internally
```

After this, **all subsequent alert drains must also dismiss** (not accept) photo alerts
until the test intentionally grants access via `_grant_full_photo_access_via_settings()`.

#### Implementation (`pages/ios/onboarding_page.py`)

```python
def tap_get_started_skip_photo_permission(self) -> bool:
    """Tap 'Get Started' and deny the photo permission alert with 'Don't Allow'.

    Returns True if 'Get Started' was visible and tapped.
    """
    by, loc = LOCATORS["btn_get_started"]
    try:
        self.wait_for(by, loc, timeout=5)
    except TimeoutException:
        return False

    self.tap(by, loc)
    self.pause(1.5)

    # Strategy 1: explicit button label (English locale)
    try:
        self.driver.execute_script(
            "mobile: alert", {"action": "accept", "buttonLabel": "Don't Allow"}
        )
        return True
    except WebDriverException:
        pass

    # Strategy 2: alert.dismiss() — covers non-English locales
    try:
        self.driver.switch_to.alert.dismiss()
    except (NoAlertPresentException, WebDriverException):
        pass  # no alert — permission already denied or not shown
    return True
```

### iOS Permission Alert Handling

#### Calendar Permission (TC-001 verified — 2026-05-06)

> **IMPORTANT — Use `driver_clean`, not `driver`**: Tests that assert on permission
> dialogs MUST use the `driver_clean` fixture (function-scoped, reinstalls the app).
> The session-scoped `driver` fixture may already have permissions granted from a
> previous test, so the dialog will not appear.

Calendar permission appears as a native iOS alert (not a button-style sheet).
Use `mobile: alert` with ordered button labels; fall back to `alert.accept()`.
If no alert appears within `timeout`, return `False` silently (permission already granted).

```python
from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import NoAlertPresentException, WebDriverException
import time

def allow_calendar_permission_if_present(self, timeout: int = 8) -> bool:
    """
    Allow iOS calendar permission alert if present. Returns True if handled.

    Tries mobile: alert with ordered button labels before falling back to
    alert.accept(). Returns False silently if no alert appears within timeout
    (i.e., permission was already granted in a previous run).
    """
    end_time = time.monotonic() + timeout
    while time.monotonic() < end_time:
        try:
            alert = self.driver.switch_to.alert
            for button_label in (
                "Allow Full Access",
                "Allow",
                "OK",
                "Allow While Using App",
            ):
                try:
                    self.driver.execute_script(
                        "mobile: alert",
                        {"action": "accept", "buttonLabel": button_label},
                    )
                    return True
                except WebDriverException:
                    continue
            alert.accept()  # generic fallback
            return True
        except (NoAlertPresentException, WebDriverException):
            time.sleep(0.5)
    return False
```

#### Photo Library Permission

```python
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
import time

def accept_photo_permission(self, record_time: bool = False) -> float | None:
    """
    Accept iOS photo library permission alert.

    Args:
        record_time: If True, returns the monotonic timestamp when accepted (t=0).
    Returns:
        float timestamp if record_time=True, else None.
    """
    try:
        WebDriverWait(self.driver, 5).until(EC.alert_is_present())
        self.driver.switch_to.alert.accept()
        t = time.monotonic()
        import logging
        logging.getLogger(__name__).info("Photo permission granted at t=%.3f", t)
        return t if record_time else None
    except TimeoutException:
        return None

def drain_native_alerts(self, max_retries: int = 5, accept: bool = True) -> int:
    """
    Accept (or dismiss) all pending native alerts.
    Returns number of alerts handled.
    """
    count = 0
    for _ in range(max_retries):
        try:
            alert = WebDriverWait(self.driver, 2).until(EC.alert_is_present())
            if accept:
                alert.accept()
            else:
                alert.dismiss()
            count += 1
            time.sleep(0.3)
        except TimeoutException:
            break
    return count
```

### "Select Photos" (iOS 14+) vs "All Photos"

iOS 14+ may show a three-option sheet:
- "Select Photos..." → opens photo picker (partial access)
- "Allow Access to All Photos" → full access (what we want for analysis tests)
- "Don't Allow"

```python
def accept_full_photo_access(self) -> bool:
    """
    Handle iOS 14+ photo permission sheet.
    Chooses "Allow Access to All Photos" for full library access.
    Returns True if handled, False if no dialog appeared.
    """
    # First check for the full-access button specifically
    try:
        full_access_btn = WebDriverWait(self.driver, 5).until(
            EC.element_to_be_clickable(
                (AppiumBy.ACCESSIBILITY_ID, "Allow Access to All Photos")
            )
        )
        full_access_btn.click()
        return True
    except TimeoutException:
        pass

    # Fallback: standard alert accept
    try:
        alert = WebDriverWait(self.driver, 3).until(EC.alert_is_present())
        alert.accept()
        return True
    except TimeoutException:
        return False
```

---

## Android Permission Handling

### Permissions Pre-granted in conftest.py

The `android_driver` fixture in `tests/android/conftest.py` pre-grants:

```python
# Pre-granted at session start (no dialog shown to test)
adb shell pm grant ai.storage.cleaner.app android.permission.READ_CONTACTS
adb shell pm grant ai.storage.cleaner.app android.permission.READ_CALENDAR
adb shell appops set ai.storage.cleaner.app MANAGE_EXTERNAL_STORAGE allow
adb shell appops set ai.storage.cleaner.app READ_MEDIA_VISUAL_USER_SELECTED allow
```

**These permissions do NOT show dialogs during tests.** If your test needs additional
permissions, add them in conftest.py OR handle the dialog in-test.

### Runtime Permission Dialog Handler

```python
def handle_android_permission_dialog(
    self,
    action: str = "allow",
    timeout: int = 3,
) -> bool:
    """
    Handle Android runtime permission dialog.

    Args:
        action: "allow", "deny", or "allow_while_using"
    Returns:
        True if dialog was found and handled.
    """
    button_texts = {
        "allow": ["Allow", "ALLOW", "允许", "While using the app", "Only this time"],
        "deny": ["Deny", "DENY", "拒绝", "Don't allow"],
        "allow_while_using": ["While using the app", "Only while using the app"],
    }

    for text in button_texts.get(action, []):
        try:
            btn = WebDriverWait(self.driver, timeout).until(
                EC.element_to_be_clickable(
                    (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("{text}")')
                )
            )
            btn.click()
            import logging
            logging.getLogger(__name__).info("Android permission '%s': tapped '%s'", action, text)
            return True
        except Exception:
            continue
    return False
```

### "All Files Access" Settings Page (Android)

When `MANAGE_EXTERNAL_STORAGE` hasn't been granted via adb, tapping Photos/Videos/Compress
opens the Settings page "Allow access to manage all files":

```python
# Already implemented in pages/android/home_page.py::HomePage
def handle_all_files_access_page_if_present(self) -> None:
    """
    If Settings "All files access" page is shown, toggle it on and go back.
    """
    toggle_xpath = (
        AppiumBy.XPATH,
        '//android.widget.TextView[@text="Allow access to manage all files"]/..'
    )
    if self.is_visible(*toggle_xpath, timeout=3):
        self.tap(*toggle_xpath)
        self.driver.back()
```

---

## Test Template for Permission-Sensitive Features

```python
@pytest.mark.smoke
@pytest.mark.ios
def test_photos_feature_with_permission(driver):
    """TC-XXX: Access photos feature — handle permission if not pre-granted."""
    from pages.ios.home_page import HomePage  # hypothetical — replace with actual page

    home = HomePage(driver)

    # Navigate to feature (may trigger permission dialog)
    home.tap_photos_feature()

    # Handle permission if it appears (iOS)
    home.drain_native_alerts(accept=True)

    # Verify feature loaded
    assert home.is_visible(*home.LOCATORS["photos_title"], timeout=15), \
        "Photos feature did not load after permission grant"
```

---

## Common Mistakes

```python
# ❌ Assuming permission dialog will always appear
alert = driver.switch_to.alert  # raises if no alert
alert.accept()

# ✅ Use try/except with short timeout
try:
    WebDriverWait(driver, 3).until(EC.alert_is_present())
    driver.switch_to.alert.accept()
except TimeoutException:
    pass  # no alert — that's fine

# ❌ Using pm grant INSIDE a test (should be in conftest)
subprocess.run(["adb", "shell", "pm", "grant", ...])

# ✅ Add to conftest.py's android_driver fixture setup
```

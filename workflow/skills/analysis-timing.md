# Skill: Analysis Timing Benchmark

## When to Use This Skill

Use this template when writing tests that **measure how long the AI analysis takes**
after the user grants photo library access for the first time.

Keywords: `analysis time`, `benchmark`, `timing`, `Analyzing`, `分析耗时`,
`t=0`, `elapsed`, `banner`, `permission_grant_time`.

---

## What We're Measuring

There are **two distinct timing scenarios**. Never mix their t=0 definitions.

### Scenario A — TC-TIMING-001: Onboarding Permission Grant
```
t=0:  alert.accept() for the iOS photo permission during "Get Started"
t_B:  Banner disappears (analysis complete)
timing_mode JSON value: "onboarding_permission"
```

### Scenario B — TC-TIMING-002: Manage Access Grant
```
t=0:  els[0].click() on "Manage Access" button on home screen
        (captured inside _grant_full_photo_access_via_settings, before Settings loads)
t_B:  Banner disappears (analysis complete)
timing_mode JSON value: "manage_access"
```

Note: `t=A` (banner appearance) is often missed because analysis may complete before
we detect the banner. In that case, we fall back to `t=B − t=0` which is still valid.

---

## iOS Analysis Timing

### Requirements for Accurate Measurement

1. **Fresh install required**: The app must have never analyzed the library before.
   Use the `driver_analysis` fixture (not `driver`) — it does a full TestFlight reinstall
   OR resets onboarding + revokes photo permission.
2. **Media seeded before session**: Photos/videos must be on device BEFORE the test runs.
   The fixture handles this.
3. **t=0 must be captured at the exact permission accept moment**, NOT when the home
   screen appears.

### t=0 Capture Strategies (in priority order)

The `conftest.py` `driver_analysis` fixture stores `t=0` in
`onboarding_page.last_permission_grant_time`. The test reads this value.

```python
# In conftest.py (existing) — DO NOT REWRITE
# last_permission_grant_time is set inside:
# - _dismiss_apple_id_popup_if_present() when it finds a permission alert
# - advance_through_onboarding() → handle_get_started_if_present() when alert appears
# - close_paywall() when a permission alert appears during paywall

# In your test:
def test_photo_analysis_time(driver_analysis):
    page = OnboardingPage(driver_analysis)

    # Complete onboarding flow (t=0 is recorded inside)
    page.advance_through_onboarding()
    page.close_paywall()

    # Read t=0
    t_zero = page.last_permission_grant_time
    assert t_zero is not None, "t=0 was never set — permission was not granted during test"
```

### Banner Detection

```python
import time
from appium.webdriver.common.appiumby import AppiumBy

# Banner XPath patterns (try all — app version may vary)
_BANNER_XPATHS = [
    '//*[contains(@label, "Analyzing")]',
    '//*[contains(@label, "Scanning")]',
    '//*[contains(@label, "Processing")]',
    '//*[contains(@name, "Analyzing")]',
]

def wait_for_analysis_start(driver, timeout: float = 30.0) -> bool:
    """Wait for analysis banner to appear. Returns True if detected."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        for xpath in _BANNER_XPATHS:
            try:
                elements = driver.find_elements(AppiumBy.XPATH, xpath)
                if elements and elements[0].is_displayed():
                    return True
            except Exception:
                pass
        time.sleep(0.15)
    return False

def wait_for_analysis_complete(driver, timeout: float = 300.0) -> float | None:
    """
    Wait for analysis banner to disappear.
    Returns the monotonic time when it disappears, or None if timeout.
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        banner_present = False
        for xpath in _BANNER_XPATHS:
            try:
                elements = driver.find_elements(AppiumBy.XPATH, xpath)
                if elements and elements[0].is_displayed():
                    banner_present = True
                    break
            except Exception:
                pass
        if not banner_present:
            return time.monotonic()
        time.sleep(0.15)
    return None  # timeout
```

### Full Test Template (iOS)

```python
import time
import json
import pytest
from pages.ios.onboarding_page import OnboardingPage

_RESULTS_FILE = "results/analysis_benchmark.json"

@pytest.mark.benchmark
@pytest.mark.ios
def test_photo_analysis_time(driver_analysis):
    """
    Benchmark: measure AI photo analysis duration from permission grant to completion.
    Uses driver_analysis fixture (fresh install via TestFlight or onboarding reset).
    """
    page = OnboardingPage(driver_analysis)

    # ── Phase 1: Complete onboarding (t=0 recorded internally) ──────────
    page.advance_through_onboarding()
    page.close_paywall()

    t_zero = page.last_permission_grant_time
    assert t_zero is not None, (
        "t=0 not captured. Photo permission may not have appeared during this run."
    )

    # ── Phase 2: Wait for analysis banner to appear ───────────────────
    banner_detected = wait_for_analysis_start(driver_analysis, timeout=30)
    if not banner_detected:
        print("WARNING: Analysis banner not detected within 30s — analysis may be instant")

    # ── Phase 3: Wait for analysis to complete ────────────────────────
    t_end = wait_for_analysis_complete(driver_analysis, timeout=300)
    assert t_end is not None, "Analysis did not complete within 300 seconds"

    elapsed = t_end - t_zero
    print(f"\nElapsed time: {elapsed:.2f} s  ({int(elapsed // 60)} min {int(elapsed % 60)} s)")

    # ── Phase 4: Save result ──────────────────────────────────────────
    result = {
        "elapsed_s": round(elapsed, 2),
        "banner_detected": banner_detected,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    try:
        with open(_RESULTS_FILE) as f:
            history = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        history = []
    history.append(result)
    with open(_RESULTS_FILE, "w") as f:
        json.dump(history, f, indent=2)

    # ── Phase 5: Assert within acceptable range ───────────────────────
    assert elapsed < 120, f"Analysis took too long: {elapsed:.1f}s (limit: 120s)"
```

### Full Test Template — Manage Access Timing (TC-TIMING-002)
<!-- Added: 2026-05-07 -->

Use this template when t=0 is the "Manage Access" tap (limited-access onboarding flow).
Requires `OnboardingPage.tap_get_started_skip_photo_permission()` to deny permission at
"Get Started" so the home screen shows "Manage Access" rather than full access.

**Key difference from TC-TIMING-001**: t=0 comes from the return value of
`_grant_full_photo_access_via_settings()` — NOT from an alert accept during onboarding.

```python
from utils.ios_permissions import _grant_full_photo_access_via_settings
from pages.ios.home_page import LOCATORS as HOME_LOCATORS

@pytest.mark.benchmark
@pytest.mark.ios
def test_manage_access_analysis_timing(driver_analysis):
    """TC-TIMING-002: Manage Access tap → analysis banner disappear."""
    driver     = driver_analysis
    onboarding = OnboardingPage(driver)
    paywall    = PaywallPage(driver)
    home       = HomePage(driver)

    # ── Phase 1: Onboarding — DENY photo permission ───────────────────
    _dismiss_from_developer_if_present(driver, timeout=15)
    # Drain initial alerts (dismiss all to keep photo permission denied)
    for _ in range(6):
        try:
            driver.switch_to.alert.dismiss()
            time.sleep(0.5)
        except Exception:
            break

    if onboarding.is_onboarding_visible(timeout=5):
        onboarding.tap_get_started_skip_photo_permission()  # denies photo access
        onboarding.advance_through_onboarding()

    # Drain post-onboarding/post-paywall alerts (dismiss photo; accept ATT)
    ...  # see test_analysis_timing.py for full drain loops

    paywall.close_paywall()  # (if present)

    # ── Phase 2: Assert 'Manage Access' visible ───────────────────────
    by_ma, loc_ma = HOME_LOCATORS["btn_manage_access"]
    try:
        home.wait_for(by_ma, loc_ma, timeout=20)
    except TimeoutException:
        pytest.fail("'Manage Access' not found — check photo-deny logic at 'Get Started'")

    # ── Phase 3: Tap 'Manage Access' — captures t=0 ───────────────────
    tapped, t_zero = _grant_full_photo_access_via_settings(driver, bundle_id=BUNDLE_ID)
    assert tapped and t_zero is not None

    # ── Phase 4–5: Banner appear + disappear (same as TC-TIMING-001) ──
    banner_appeared, banner_label = False, ""
    deadline = time.monotonic() + BANNER_APPEAR_TIMEOUT
    while time.monotonic() < deadline:
        el = _find_analysis_banner(driver)
        if el:
            banner_label = el.get_attribute("label") or "<unknown>"
            banner_appeared = True
            break
        time.sleep(0.15)

    deadline2 = time.monotonic() + ANALYSIS_COMPLETE_TIMEOUT
    analysis_end_time = None
    while time.monotonic() < deadline2:
        if not _banner_present(driver):
            analysis_end_time = time.monotonic()
            break
        time.sleep(0.2)

    elapsed = (analysis_end_time or time.monotonic()) - t_zero
    _report_result(elapsed, banner_detected=banner_appeared,
                   banner_label=banner_label, timing_mode="manage_access")
    _save_benchmark_result(elapsed, banner_detected=banner_appeared,
                           timing_mode="manage_access", banner_label=banner_label)
    assert elapsed > 0
```

---

## Shared Helpers (`tests/ios/test_analysis_timing.py`)

`_report_result()` and `_save_benchmark_result()` are shared by both TC-TIMING-001 and
TC-TIMING-002. Always pass `timing_mode=` explicitly:

```python
_report_result(elapsed, banner_detected=True, timing_mode="manage_access")
_save_benchmark_result(elapsed, banner_detected=True, timing_mode="manage_access")
```

The `timing_mode` field is written into `results/analysis_benchmark.json` so results
from the two scenarios can be filtered during analysis.

---

## Android Analysis Timing

### Key Difference

Android conftest pre-grants all permissions via `adb appops`, so there is no runtime
permission alert during the test. `t=0` is defined as the moment the home screen
finishes loading (after paywall close).

```python
@pytest.mark.benchmark
@pytest.mark.android
def test_photo_analysis_time(android_driver):
    """Android analysis timing — t=0 is home screen load complete."""
    from pages.android.onboarding_page import OnboardingPage
    from pages.android.home_page import HomePage

    ob = OnboardingPage(android_driver)
    ob.advance_through_onboarding()
    ob.close_paywall()

    # t=0: home screen visible
    home = HomePage(android_driver)
    home.wait_for(*home.LOCATORS["tab_bar"], timeout=20)
    t_zero = time.monotonic()

    banner_detected = wait_for_analysis_start(android_driver, timeout=30)
    t_end = wait_for_analysis_complete(android_driver, timeout=300)
    assert t_end is not None

    elapsed = t_end - t_zero
    print(f"\nAndroid elapsed: {elapsed:.2f}s")
```

---

## Known Issues

1. **Banner detection rate**: ~15% of runs detect the banner (`banner_detected: true`).
   Analysis often completes before the 30s detection window starts properly.
   → Mitigation: start polling immediately after home screen appears, not after paywall.

2. **"Manage access" fallback**: If the photo permission was previously denied, iOS
   shows a Settings redirect instead of the normal alert. The conftest handles this
   by navigating to Settings → "Allow All Photos". When this path is taken,
   `last_permission_grant_time` is updated to the Settings toggle moment.

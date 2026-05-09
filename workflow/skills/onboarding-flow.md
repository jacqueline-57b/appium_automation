# Skill: Onboarding Flow

## When to Use This Skill

Use this template when a test requires the app to start from the **onboarding flow**
(fresh install or reset state) and reach the **home screen**.

Keywords that trigger this skill: `onboarding`, `first launch`, `引导`, `fresh install`,
`smoke`, `Get Started`, `paywall`, `GDPR`.

---

## Quick Use (pipeline-agent fast-path)

If this skill is ACTIVE and the test needs to reach the home screen, insert this
code block directly — no redesign needed:

```python
# ── Reach home screen from onboarding ─────────────────────────────────────────
from pages.ios.onboarding_page import LOCATORS as ONBOARDING_LOCATORS, OnboardingPage
from pages.ios.home_page import LOCATORS as HOME_LOCATORS

onboarding = OnboardingPage(driver)
onboarding.advance_to_home()   # handles GDPR + slides + email skip + paywall

assert onboarding.is_visible(*HOME_LOCATORS["tab_bar"], timeout=20), \
    "Home Tab Bar not visible after onboarding — paywall not closed?"
```

**Android equivalent:**

```python
from pages.android.onboarding_page import LOCATORS as ONBOARDING_LOCATORS, OnboardingPage

page = OnboardingPage(driver)
page.advance_through_onboarding()
page.close_paywall()
assert page.is_visible(*ONBOARDING_LOCATORS["tab_bar"], timeout=20), \
    "Home CTA not visible after Android onboarding"
```

---

## iOS Onboarding Flow

### Complete Flow Sequence

```
[GDPR Dialog]          WebView overlay — first launch only
  ↓ tap "Consent"
[Welcome Screen]       "Get Started" button
  ↓ tap "Get Started" → iOS photo permission alert may appear
[Photo Permission]     System alert: "Allow Access to All Photos" (optional)
  ↓ accept
[Onboarding Slides]   Up to 4 slides on fresh install; only 1 slide after conftest plist reset
  ↓ tap "Continue" (up to 4×; advance_to_home() handles variable count automatically)
[Email Step]           Optional (email_collector A/B variant): "Skip For Now"
  ↓ skip if present
[Paywall]              Subscription / free-trial — may have TWO layers
  ↓ close both (PaywallPage.close_paywall, max_rounds=2)
[Home Screen]         Tab Bar visible = success
```

### Existing Implementation

All steps above are implemented in `pages/ios/onboarding_page.py::OnboardingPage`
and `pages/ios/paywall_page.py::PaywallPage`:

```python
from pages.ios.onboarding_page import OnboardingPage
from pages.ios.paywall_page import PaywallPage

onboarding = OnboardingPage(driver)
paywall    = PaywallPage(driver)

# Option A: full automated flow (recommended)
onboarding.advance_to_home()  # handles GDPR, slides, email skip, AND closes paywall internally

# Option B: step by step
onboarding.handle_gdpr_if_present()
onboarding.handle_get_started_if_present()   # also accepts photo permission
onboarding.advance_through_onboarding()      # taps Continue (variable count, up to 4)
onboarding.skip_email_if_present()
paywall.close_paywall()                      # DO NOT call onboarding.close_paywall() — does not exist
```

> **IMPORTANT**: `close_paywall()` lives on **`PaywallPage`**, not `OnboardingPage`.
> Calling `onboarding.close_paywall()` raises `AttributeError`.
> Use `advance_to_home()` (which handles everything including paywall) or
> create a `PaywallPage` instance separately.

### conftest.py Handles Pre-reset

The `driver` fixture in `tests/ios/conftest.py` already:
- Resets onboarding state via UserDefaults plist manipulation (real device)
- OR does fullReset (simulator)
- Sets `marketing_onboarding_slides_layout = "0"` which forces **single-slide mode**
  (the app shows only 1 Continue slide instead of up to 4 before the paywall)
- Dismisses Apple ID popups
- Dismisses initial GDPR if configured

**After a conftest plist reset, `advance_through_onboarding()` will only see 1 slide.**
This is expected — `ONBOARDING_STEPS = 4` in code but the guard loop exits early.

**You do NOT need to add reset logic in your test.**

### iOS Onboarding Key Locators (all verified)

```python
LOCATORS = {
    "btn_consent":       (AppiumBy.ACCESSIBILITY_ID, "Consent"),
    "btn_get_started":   (AppiumBy.ACCESSIBILITY_ID, "Get Started"),
    "btn_continue":      (AppiumBy.ACCESSIBILITY_ID, "Continue"),
    "btn_skip_email":    (AppiumBy.ACCESSIBILITY_ID, "Skip For Now"),
    "lbl_paywall_title": (AppiumBy.ACCESSIBILITY_ID, "Free Trial Enabled"),
    "btn_close_paywall": (AppiumBy.ACCESSIBILITY_ID, "ic CloseSmall"),
    "tab_bar":           (AppiumBy.ACCESSIBILITY_ID, "Tab Bar"),
}
```

---

## Android Onboarding Flow

### Complete Flow Sequence

```
[App Launch]       adb pm clear already done in conftest
[GDPR]             "Consent" button (UiAutomator)
  ↓
[Onboarding]       "Continue" / "Start now" / "Get Started" (XPath multi-text)
  ↓
[Paywall]          Close via tap_by_percent(0.93, 0.08) — coordinate fallback
  ↓
[Home]             "Smart Clean Now" CTA visible = success
```

### Existing Implementation

```python
from pages.android.onboarding_page import LOCATORS, OnboardingPage

page = OnboardingPage(driver)

page.advance_through_onboarding()
page.close_paywall()
assert page.is_visible(*LOCATORS["tab_bar"], timeout=20)
```

### Android Onboarding Key Locators (verified)

```python
LOCATORS = {
    "btn_consent":   (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("Consent")'),
    "btn_continue":  (AppiumBy.XPATH, '//*[@text="Continue" or @text="Start now" or @text="Get Started"]'),
    "tab_bar":       (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("Smart Clean Now")'),
}
```

---

## Test Template Using This Skill

```python
@pytest.mark.smoke
@pytest.mark.ios  # or android
def test_onboarding_completes_to_home(driver):
    """Verify full first-launch onboarding flow reaches home screen."""
    from pages.ios.onboarding_page import LOCATORS as ONBOARDING_LOCATORS, OnboardingPage

    onboarding = OnboardingPage(driver)

    # Step 1: Confirm onboarding started
    assert onboarding.is_visible(*ONBOARDING_LOCATORS["btn_get_started"], timeout=15), \
        "Onboarding welcome screen not shown"

    # Step 2: Complete onboarding + close paywall (advance_to_home handles both)
    onboarding.advance_to_home()

    # Step 3: Confirm home screen
    from pages.ios.home_page import LOCATORS as HOME_LOCATORS
    assert onboarding.is_visible(*HOME_LOCATORS["tab_bar"], timeout=20), \
        "Home Tab Bar not visible after completing onboarding"
```

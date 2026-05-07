# Skill: Onboarding Flow

## When to Use This Skill

Use this template when a test requires the app to start from the **onboarding flow**
(fresh install or reset state) and reach the **home screen**.

Keywords that trigger this skill: `onboarding`, `first launch`, `引导`, `fresh install`,
`smoke`, `Get Started`, `paywall`, `GDPR`.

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
[Onboarding Slides]   Screens 0–4, each has "Continue" CTA
  ↓ tap "Continue" × 5
[Email Step]           Optional (email_collector A/B variant): "Skip For Now"
  ↓ skip if present
[Paywall]              Subscription / free-trial — may have TWO layers
  ↓ close both
[Home Screen]         Tab Bar visible = success
```

### Existing Implementation

All steps above are implemented in `pages/ios/onboarding_page.py::OnboardingPage`:

```python
from pages.ios.onboarding_page import OnboardingPage

page = OnboardingPage(driver)

# Option A: full automated flow
page.advance_through_onboarding()  # handles GDPR, slides, email skip
page.close_paywall()               # handles 1 or 2 paywall layers
assert page.is_visible(*page.LOCATORS["tab_bar"], timeout=15)

# Option B: step by step
page.handle_gdpr_if_present()
page.handle_get_started_if_present()   # also accepts photo permission
page.advance_through_slides()          # taps Continue × 5
page.skip_email_if_present()
page.close_paywall()
```

### conftest.py Handles Pre-reset

The `driver` fixture in `tests/ios/conftest.py` already:
- Resets onboarding state via UserDefaults plist manipulation (real device)
- OR does fullReset (simulator)
- Dismisses Apple ID popups
- Dismisses initial GDPR if configured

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
from pages.android.onboarding_page import OnboardingPage

page = OnboardingPage(driver)

page.advance_through_onboarding()
page.close_paywall()
assert page.is_visible(*page.LOCATORS["tab_bar"], timeout=20)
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
    from pages.ios.onboarding_page import OnboardingPage

    page = OnboardingPage(driver)

    # Step 1: Confirm onboarding started
    assert page.is_visible(*page.LOCATORS["btn_get_started"], timeout=15), \
        "Onboarding welcome screen not shown"

    # Step 2: Complete onboarding
    page.advance_through_onboarding()

    # Step 3: Close paywall
    page.close_paywall()

    # Step 4: Confirm home screen
    assert page.is_visible(*page.LOCATORS["tab_bar"], timeout=20), \
        "Home Tab Bar not visible after completing onboarding"
```

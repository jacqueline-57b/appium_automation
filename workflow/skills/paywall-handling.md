# Skill: Paywall Handling

## When to Use This Skill

Use this template when a test encounters the **Superwall paywall** (subscription screen).
The paywall can appear at the end of onboarding or mid-flow on certain features.

Keywords: `paywall`, `subscription`, `free trial`, `付费墙`, `close paywall`,
`ic CloseSmall`, `Free Trial Enabled`, `Claim Offer`.

---

## Quick Use (pipeline-agent fast-path)

If this skill is ACTIVE and the test needs to dismiss a paywall, insert directly:

```python
# ── iOS: close paywall (1 or 2 layers) ────────────────────────────────────────
from pages.ios.paywall_page import PaywallPage

PaywallPage(driver).close_paywall()   # max_rounds=2, drains alerts, handles GDPR
```

```python
# ── Android: close paywall ────────────────────────────────────────────────────
from pages.android.onboarding_page import OnboardingPage

OnboardingPage(driver).close_paywall()
```

---

## Key Facts About the AI Cleaner Paywall

1. **Two-layer paywall**: The app can show TWO sequential paywall screens.
   - Layer 1: right-side close button (`ic CloseSmall`, upper-right area)
   - Layer 2: left-side close button (upper-left area) — appears after dismissing Layer 1
2. **Superwall WebView**: The paywall is rendered in a WebView — not native UI.
   Locators are fragile; multiple fallback strategies are essential.
3. **Permission alerts during paywall**: iOS photo/camera permission may appear
   WHILE the paywall is displayed. Must drain alerts before attempting to close.
4. **GDPR may reappear**: After paywall, GDPR dialog occasionally re-shows (max 5×).
5. **Timing**: The close button may take 3–5 seconds to become tappable after the
   paywall animation completes.

---

## iOS Paywall Handling

### Existing Implementation (use this — do NOT rewrite)

```python
from pages.ios.paywall_page import PaywallPage

paywall = PaywallPage(driver)

# Check if paywall is showing
is_showing = paywall.is_paywall_visible()  # checks "Free Trial Enabled" or "Claim Offer"

# Close all paywall layers (handles 1 or 2 layers automatically, max_rounds=2)
paywall.close_paywall()  # drains alerts, handles GDPR; do NOT call onboarding.close_paywall()
```

> **IMPORTANT**: `close_paywall()` is on **`PaywallPage`**, not `OnboardingPage`.
> Calling `OnboardingPage(driver).close_paywall()` raises `AttributeError`.
> Use `OnboardingPage.advance_to_home()` to complete the entire onboarding+paywall
> sequence in one call, or create a `PaywallPage` instance separately.

### close_paywall() internals (for reference only — already in paywall_page.py)

```python
def close_paywall(self, max_rounds: int = 2) -> None:
    """Close 1 or 2 paywall layers. Drains native alerts between attempts."""
    for attempt in range(max_rounds):
        # 1. Drain native permission alerts first
        self._drain_native_alerts()

        # 2. Try to close one paywall layer
        closed = self._close_one_paywall()
        if not closed:
            break

        # 3. Short pause for animation
        self.pause(1.5)

    # 4. Drain GDPR that may reappear
    for _ in range(5):
        if not self._dismiss_gdpr_if_present():
            break
```

### Close Button Locators (three-layer fallback — do NOT simplify)

```python
# Strategy 1: accessibility ID (fastest, works most of the time)
(AppiumBy.ACCESSIBILITY_ID, "ic CloseSmall")

# Strategy 2: unnamed Button in expected position
# Layer 1 (first paywall): right-side × → loc_x > 200 AND loc_y < 120
# Layer 2 (second paywall): left-side × → loc_x < 80 AND loc_y < 200
buttons = driver.find_elements(AppiumBy.CLASS_NAME, "XCUIElementTypeButton")
unnamed = [b for b in buttons if not b.get_attribute("name")]

# Strategy 3: coordinate tap (last resort, device-specific)
# iPhone XR (375×812 pt logical): right-upper = (323, 63)
driver.execute_script("mobile: tap", {"x": 323, "y": 63})
```

---

## Android Paywall Handling

### Existing Implementation

```python
from pages.android.onboarding_page import OnboardingPage

page = OnboardingPage(driver)
page.close_paywall()
```

### Android Paywall Close Strategies

```python
# Strategy 1: "Continue for free" text button
(AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("Continue for free")')

# Strategy 2: back button (Android physical/virtual back)
driver.back()

# Strategy 3: coordinate tap (device-specific fallback)
# tap_by_percent(0.93, 0.08)  → upper-right ×
```

---

## Test Template When Paywall Appears Mid-Flow

```python
# Pattern: Navigate to a feature that triggers paywall, close it, proceed

def navigate_to_feature_through_paywall(self) -> None:
    """Navigate to feature; close paywall if it appears."""
    self.tap(*self.LOCATORS["feature_card"])

    # Feature may show paywall for non-subscribed users
    from pages.ios.paywall_page import PaywallPage
    paywall = PaywallPage(self.driver)
    if paywall.is_paywall_visible():
        paywall.close_paywall()  # max_rounds=2

    # Now the feature screen should be visible
    self.wait_for(*self.LOCATORS["feature_title"], timeout=10)
```

Also fix the Android section — `close_paywall()` lives on `OnboardingPage` for Android (not PaywallPage):

```python
# Android only — PaywallPage is iOS-specific
from pages.android.onboarding_page import OnboardingPage

page = OnboardingPage(driver)
page.close_paywall()
```

---

## Common Mistakes to Avoid

```python
# ❌ Assuming single-layer paywall
if self.is_visible("ic CloseSmall"):
    self.tap("ic CloseSmall")  # misses second layer

# ✅ Use the existing close_paywall() which handles multiple layers
from pages.ios.paywall_page import PaywallPage
PaywallPage(self.driver).close_paywall()

# ❌ Calling close_paywall() on OnboardingPage (method does not exist there)
from pages.ios.onboarding_page import OnboardingPage
OnboardingPage(self.driver).close_paywall()   # AttributeError

# ✅ Either use PaywallPage directly, or advance_to_home() which handles both
from pages.ios.onboarding_page import OnboardingPage
OnboardingPage(self.driver).advance_to_home()  # handles onboarding + paywall

# ❌ Not waiting for close button to appear
self.tap(AppiumBy.ACCESSIBILITY_ID, "ic CloseSmall")  # may fail — button not ready

# ✅ Wait for clickable first
self.wait_for_clickable(AppiumBy.ACCESSIBILITY_ID, "ic CloseSmall", timeout=8)
self.tap(AppiumBy.ACCESSIBILITY_ID, "ic CloseSmall")
```

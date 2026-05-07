"""
OnboardingPage (Android)
------------------------
Page Object for the AI Cleaner Android onboarding flow.

Responsibilities:
  - GDPR consent dialog handling
  - Onboarding carousel navigation (Continue through all slides)

Paywall logic lives in PaywallPage (pages/android/paywall_page.py).
Home screen interactions live in HomePage (pages/android/home_page.py).

App launch flow (Jetpack Compose – no stable resource IDs, uses text/content-desc):

  [GDPR Dialog]  WebView consent overlay (first launch only)
     ↓ tap "Consent"
  [Screen 1]  "AI Smart Cleaning"
  [Screen 2]  "Your device, clutter free"
  [Screen 3]  "Compress"
     ↓ tap "Continue" on each screen
  [Paywall]   Free-trial subscription offer  → PaywallPage.close_paywall()
  [Home]  Main navigation / Tab Bar

NOTE ON LOCATORS
----------------
Android Jetpack Compose apps typically expose elements via:
  - content-desc  → AppiumBy.ACCESSIBILITY_ID
  - visible text  → AppiumBy.ANDROID_UIAUTOMATOR  new UiSelector().text("…")

If locators fail after an app update, inspect the live page source with:
    adb shell uiautomator dump /sdcard/ui.xml && adb pull /sdcard/ui.xml
or use Appium Inspector connected to the running session.
"""
import logging

from appium.webdriver.common.appiumby import AppiumBy

from android_config import ANIMATION_WAIT, LONG_WAIT
from pages.android.base_page import BasePage

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Locators
# ---------------------------------------------------------------------------
LOCATORS = {
    # ── GDPR consent dialog ─────────────────────────────────────────────────
    # The dialog is a WebView overlay; "Consent" is the button text.
    "btn_consent": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("Consent")',
    ),

    # ── Onboarding CTAs ─────────────────────────────────────────────────────
    # Real device adds a "Welcome to Ai Cleaner!" splash screen with "Get Started"
    # before the normal carousel. Emulator skips straight to "AI Smart Cleaning".
    # Screen 1 & 2 use "Continue"; Screen 3 (last) uses "Start now".
    "btn_continue": (
        AppiumBy.XPATH,
        '//*[@text="Continue" or @text="Start now" or @text="Get Started"]',
    ),

    # First-screen anchor – confirms we are on the onboarding flow.
    # Matches both the emulator ("AI Smart Cleaning") and the real-device
    # welcome splash ("Welcome to Ai Cleaner!").
    "txt_first_screen": (
        AppiumBy.XPATH,
        '//*[contains(@text,"Smart Clean") or contains(@text,"Welcome to Ai Cleaner")]',
    ),
}

# Maximum onboarding screens to loop through (exits early if paywall appears)
ONBOARDING_STEPS = 5


class OnboardingPage(BasePage):
    """Interactions for GDPR dialog and onboarding carousel."""

    # ── GDPR ──────────────────────────────────────────────────────────────────

    def is_consent_visible(self, timeout=5) -> bool:
        by, loc = LOCATORS["btn_consent"]
        return self.is_visible(by, loc, timeout)

    def handle_consent_if_present(self, timeout=10):
        """Dismiss the GDPR consent dialog if it is present."""
        if not self.is_consent_visible(timeout):
            logger.info("No GDPR consent dialog detected – skipping")
            return
        logger.info("GDPR consent dialog detected – dismissing")
        by, loc = LOCATORS["btn_consent"]
        self.tap(by, loc)
        self.pause(ANIMATION_WAIT)

    # ── Onboarding ────────────────────────────────────────────────────────────

    def is_onboarding_visible(self, timeout=LONG_WAIT) -> bool:
        """Return True when the onboarding Continue button or first-screen text is shown."""
        by, loc = LOCATORS["btn_continue"]
        visible = self.is_visible(by, loc, timeout)
        if not visible:
            by2, loc2 = LOCATORS["txt_first_screen"]
            visible = self.is_visible(by2, loc2, timeout=5)
        logger.info("Onboarding visible: %s", visible)
        return visible

    def tap_continue(self):
        """Tap the Continue CTA on the current onboarding screen."""
        by, loc = LOCATORS["btn_continue"]
        self.tap(by, loc)
        self.pause(ANIMATION_WAIT)

    def _dismiss_runtime_permissions(self, max_rounds=3):
        """
        Grant any Android runtime permission dialog (contacts, storage, calendar, etc.)
        that is blocking the screen.  Notification dialogs are denied.

        Safe to call between onboarding and paywall – only taps when a dialog
        is actually present; skips quickly otherwise.
        """
        # Permission dialogs that should be GRANTED (contacts, media, calendar…)
        allow_locators = [
            (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().textContains("Allow access to all")'),
            (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("While using the app")'),
            (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("Allow")'),
        ]
        # Notification-only dialogs that should be DENIED
        deny_notif_locators = [
            (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("Don\u2019t allow")'),
            (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("Don\'t allow")'),
            (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().textMatches("Don.t allow")'),
        ]
        notif_title_by, notif_title_loc = (
            AppiumBy.ANDROID_UIAUTOMATOR,
            'new UiSelector().textContains("notifications")',
        )
        for _ in range(max_rounds):
            dismissed = False
            # 1. Grant any "Allow" permission dialog that is NOT a notification dialog
            for by, loc in allow_locators:
                if self.is_visible(by, loc, timeout=2):
                    self.tap(by, loc)
                    logger.info("Granted runtime permission (Allow): %s", loc)
                    self.pause(1)
                    dismissed = True
                    break
            if not dismissed:
                # 2. Only deny if the notification dialog is explicitly detected
                if self.is_visible(notif_title_by, notif_title_loc, timeout=2):
                    for by, loc in deny_notif_locators:
                        if self.is_visible(by, loc, timeout=2):
                            self.tap(by, loc)
                            logger.info("Denied notification permission: %s", loc)
                            self.pause(1)
                            dismissed = True
                            break
            if not dismissed:
                break  # no dialog found in this round – stop

    def advance_through_onboarding(self):
        """
        Tap Continue through all onboarding screens.

        Stops early when:
          - The paywall becomes visible (normal completion), or
          - The Continue button disappears (unexpected screen change).
        GDPR consent overlays are dismissed automatically at each step.
        """
        from pages.android.paywall_page import PaywallPage  # local import avoids circularity
        paywall = PaywallPage(self.driver)

        for step in range(ONBOARDING_STEPS):
            logger.info("Onboarding step %d / %d", step + 1, ONBOARDING_STEPS)

            # Dismiss any GDPR that popped between slides
            self.handle_consent_if_present(timeout=2)

            # Stop if paywall already visible
            if paywall.is_paywall_visible(timeout=2):
                logger.info("Paywall appeared at step %d – stopping onboarding loop", step + 1)
                self.pause(2)
                return

            # Stop if Continue button disappeared
            by_cta, loc_cta = LOCATORS["btn_continue"]
            if not self.is_visible(by_cta, loc_cta, timeout=5):
                logger.info("Continue button not found at step %d – stopping", step + 1)
                return

            self.tap_continue()

    # ── Paywall convenience delegations ───────────────────────────────────────
    # These keep the existing test API working when tests call
    # onboarding.is_paywall_visible() / onboarding.close_paywall().

    def is_paywall_visible(self, timeout=10) -> bool:
        """Delegate to PaywallPage.is_paywall_visible()."""
        from pages.android.paywall_page import PaywallPage
        return PaywallPage(self.driver).is_paywall_visible(timeout=timeout)

    def close_paywall(self):
        """Delegate to PaywallPage.close_paywall()."""
        from pages.android.paywall_page import PaywallPage
        PaywallPage(self.driver).close_paywall()

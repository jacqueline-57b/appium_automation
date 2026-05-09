"""
OnboardingPage (iOS)
--------------------
Page Object for the AI Cleaner onboarding flow.

Responsibilities:
  - GDPR consent dialog handling
  - Onboarding carousel navigation (Welcome → slides → email check)
  - High-level flow helper: advance_to_home()

Paywall logic lives in PaywallPage (pages/ios/paywall_page.py).
Home screen interactions live in HomePage (pages/ios/home_page.py).

App launch flow (verified via Appium page source inspection – v5.6 build 1893):

  [GDPR Dialog]       Web-view based consent overlay (only on fresh install)
     ↓ tap "Consent" or "Do not consent"
  [Welcome Screen]    "Welcome to Ai Cleaner!" + "Get Started" button
                      (photo permission pre-prompt)
     ↓ tap "Get Started"
  [iOS Photo Dialog]  System permission dialog (if not yet granted)
     ↓ allow / skip
  [Screen 0]  Feature animation – onboarding slides
  [Screen 1]  Feature animation
  [Screen 2]  Feature animation
     ↓ tap "Continue" on each screen (4 slides total on fresh install)
  [Email Check]  Optional email-collector step ("Skip for now")
  [Paywall]      Subscription / free-trial offer  → PaywallPage.close_paywall()

All locator values have been verified against live app page source.
"""
import logging

from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import (
    NoAlertPresentException,
    StaleElementReferenceException,
    TimeoutException,
    WebDriverException,
)

from ios_config import ANIMATION_WAIT
from pages.ios.base_page import BasePage

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Locators  (verified against live app page source)
# ---------------------------------------------------------------------------
LOCATORS = {
    # ── GDPR consent dialog (WebView overlay, first launch only) ───────────
    "btn_consent": (
        AppiumBy.ACCESSIBILITY_ID,
        "Consent",
    ),
    "btn_do_not_consent": (
        AppiumBy.ACCESSIBILITY_ID,
        "Do not consent",
    ),

    # ── Onboarding screens ──────────────────────────────────────────────────
    # Welcome / photo-permission pre-prompt (FIRST screen after onboarding reset)
    # Verified via Appium page source: XCUIElementTypeButton name="Get Started"
    "btn_get_started": (
        AppiumBy.ACCESSIBILITY_ID,
        "Get Started",
    ),

    # "Continue" CTA present on every feature-slide step
    "btn_continue": (
        AppiumBy.ACCESSIBILITY_ID,
        "Continue",
    ),

    # First-screen anchor text – used to confirm we're on onboarding slides
    # Verified via debug_source.py (Slide 1 actual headline)
    "txt_first_screen": (
        AppiumBy.ACCESSIBILITY_ID,
        "Eliminate Duplicates",
    ),

    # ── Email leak check screen (last onboarding step in email-collector variant) ──
    "btn_skip_email": (
        AppiumBy.ACCESSIBILITY_ID,
        "Skip For Now",
    ),
}

# Number of feature screens before the paywall.
# Verified on fresh install (driver_clean): exactly 3 Continue taps succeed;
# the 4th slide never loads before the paywall appears.
ONBOARDING_STEPS = 4


class OnboardingPage(BasePage):
    """Interactions for the GDPR dialog and onboarding carousel."""

    # ── Apple ID / system account popup ─────────────────────────────────────

    def dismiss_apple_id_popup_if_present(self):
        """
        Dismiss the 'Sign in with Apple ID' (or similar) popup if it appears.
        Tries native alert dismiss first, then falls back to tapping 'Cancel'.
        """
        # 1. Native iOS UIAlertController
        try:
            self.driver.switch_to.alert.dismiss()
            logger.info("Apple ID alert dismissed via switch_to.alert")
            self.pause(1)
            return
        except Exception:
            pass

        # 2. In-app Cancel button
        if self.is_visible(AppiumBy.ACCESSIBILITY_ID, "Cancel", timeout=5):
            self.tap(AppiumBy.ACCESSIBILITY_ID, "Cancel")
            logger.info("Apple ID popup dismissed via 'Cancel' button")

    # ── GDPR Consent dialog ───────────────────────────────────────────────────

    def is_consent_dialog_visible(self, timeout=5) -> bool:
        by, loc = LOCATORS["btn_consent"]
        return self.is_visible(by, loc, timeout)

    def handle_consent_if_present(self, accept: bool = True, wait: int = 10):
        """
        Dismiss the GDPR consent dialog if it is present.

        Args:
            accept: True → tap "Consent"; False → tap "Do not consent"
            wait:   Seconds to wait for the dialog to appear (use a short value
                    like 2-3 when polling between navigation steps).
        """
        if not self.is_consent_dialog_visible(timeout=wait):
            logger.info("No GDPR consent dialog detected, skipping")
            return

        logger.info("GDPR consent dialog detected – dismissing (accept=%s)", accept)
        if accept:
            by, loc = LOCATORS["btn_consent"]
        else:
            by, loc = LOCATORS["btn_do_not_consent"]

        self.tap(by, loc)
        self.pause(ANIMATION_WAIT)
        logger.info("Consent dialog dismissed")

    # ── Presence checks ───────────────────────────────────────────────────────

    def is_onboarding_visible(self, timeout=20) -> bool:
        """Return True when any onboarding screen is displayed.

        Checks in order of appearance in the flow:
          1. "Get Started" button  – welcome / photo-permission pre-prompt screen
          2. "Continue" button     – feature-slide screens
          3. "Eliminate Duplicates"– slide 1 anchor text (fallback)
          4. "Skip for now"        – email-check screen (last onboarding step)
        """
        # 1. Welcome screen ("Get Started" button)
        by, loc = LOCATORS["btn_get_started"]
        if self.is_visible(by, loc, timeout):
            logger.info("Onboarding visible: True (Get Started screen)")
            return True
        # 2. Feature-slide "Continue" button (most common entry; short timeout)
        by2, loc2 = LOCATORS["btn_continue"]
        if self.is_visible(by2, loc2, timeout=3):
            logger.info("Onboarding visible: True (Continue button)")
            return True
        # 3. Slide 1 anchor text
        by3, loc3 = LOCATORS["txt_first_screen"]
        if self.is_visible(by3, loc3, timeout=2):
            logger.info("Onboarding visible: True (Eliminate Duplicates text)")
            return True
        # 4. Email-check screen
        by4, loc4 = LOCATORS["btn_skip_email"]
        visible = self.is_visible(by4, loc4, timeout=2)
        logger.info("Onboarding visible: %s", visible)
        return visible

    # ── Step navigation ───────────────────────────────────────────────────────

    def tap_continue(self):
        """Tap the Continue CTA on the current onboarding step."""
        by, loc = LOCATORS["btn_continue"]
        self.tap(by, loc)

    def swipe_to_next_screen(self):
        """Swipe left to advance one onboarding step."""
        self.swipe_left()
        self.pause(ANIMATION_WAIT)

    def _skip_email_check_if_present(self, timeout=5) -> bool:
        """Tap 'Skip for now' on the email leak check screen if it is visible.

        Returns True if the screen was found and dismissed.
        """
        by, loc = LOCATORS["btn_skip_email"]
        if self.is_visible(by, loc, timeout):
            logger.info("Email check screen detected – tapping 'Skip for now'")
            self.tap(by, loc)
            self.pause(ANIMATION_WAIT)
            return True
        return False

    def _handle_get_started_if_present(self, timeout=5) -> bool:
        """Tap 'Get Started' on the welcome / photo-permission pre-prompt screen.

        After tapping, the app may display the iOS system photo-permission dialog.
        We accept it so the onboarding slides can proceed.

        Returns True if the screen was found and dismissed.
        """
        by, loc = LOCATORS["btn_get_started"]
        if not self.is_visible(by, loc, timeout):
            return False
        logger.info("Welcome screen ('Get Started') detected – tapping")
        self.tap(by, loc)
        self.pause(1)
        # Accept the iOS system photo-permission dialog if it appears.
        try:
            alert = self.driver.switch_to.alert
            logger.info("iOS photo permission dialog: '%s' – accepting", alert.text)
            alert.accept()
            self.pause(1)
        except Exception:
            # Dialog not present (permission already granted or handled elsewhere)
            pass
        return True

    def tap_get_started_skip_photo_permission(self) -> bool:
        """Tap 'Get Started' and deny the photo permission alert with 'Don't Allow'.

        Leaves the app in a limited-access state so 'Manage Access' appears
        on the home screen — required for TC-TIMING-002 analysis timing flow.

        Returns True if 'Get Started' was visible and tapped, False otherwise.
        """
        by, loc = LOCATORS["btn_get_started"]
        try:
            self.wait_for(by, loc, timeout=5)
        except TimeoutException:
            return False

        logger.info("'Get Started' detected – tapping (will deny photo access)")
        self.tap(by, loc)
        self.pause(1.5)

        # Deny the iOS photo permission alert so the app shows 'Manage Access' later.
        # Strategy 1: mobile: alert with explicit "Don't Allow" button label.
        try:
            self.driver.execute_script(
                "mobile: alert",
                {"action": "accept", "buttonLabel": "Don't Allow"},
            )
            logger.info("Photo permission denied via 'Don't Allow' (mobile:alert)")
            return True
        except WebDriverException:
            pass

        # Strategy 2: generic alert.dismiss() — covers non-English device locales.
        try:
            self.driver.switch_to.alert.dismiss()
            logger.info("Photo permission denied via alert.dismiss() (fallback)")
        except (NoAlertPresentException, WebDriverException):
            logger.info("No photo permission alert appeared after 'Get Started'")

        return True

    def advance_through_onboarding(self, use_swipe: bool = False):
        """
        Advance through all onboarding screens until the paywall appears.

        Optimised for driver_clean (fresh install): the sequence is fixed, so
        we do NOT poll for paywall/email/GDPR on every slide step.  The only
        per-step guard is the Continue-button visibility check, which acts as a
        natural early-exit if the screen transitions unexpectedly.

        Flow (v5.6 build 1893, fresh install via driver_clean):
          1. Welcome screen ("Get Started") – never present; check times out fast
          2. Feature slides – tap "Continue" up to ONBOARDING_STEPS (3) times
          3. Email-check screen ("Skip for now") – never present; check times out fast
          4. Paywall – caller's responsibility once this method returns

        Args:
            use_swipe: When True, swipe left instead of tapping a Continue button.
        """
        # ── Step 1: Welcome / photo-permission pre-prompt ──────────────────────
        self._handle_get_started_if_present(timeout=2)

        # ── Step 2: Feature slides ─────────────────────────────────────────────
        for step in range(ONBOARDING_STEPS):
            logger.info("Onboarding step %d / %d", step + 1, ONBOARDING_STEPS)

            by_cta, loc_cta = LOCATORS["btn_continue"]
            if not self.is_visible(by_cta, loc_cta, timeout=2):
                logger.info("Continue button not found at step %d – stopping", step + 1)
                return

            try:
                if use_swipe:
                    self.swipe_to_next_screen()
                else:
                    self.tap_continue()
            except StaleElementReferenceException:
                logger.info(
                    "Continue button went stale at step %d – screen transitioned",
                    step + 1,
                )
                self.pause(0.5)
                continue

        # ── Step 3: Email check screen (after last slide) ──────────────────────
        # Use a longer timeout because the email-collector screen can take several
        # seconds to render after the final slide tap.
        self._skip_email_check_if_present(timeout=8)

    # ── Full flow shortcuts ───────────────────────────────────────────────────

    def complete_onboarding(self, use_swipe: bool = False):
        """
        Walk through the entire onboarding.
        Handles GDPR dialog if present, then taps through all feature screens.
        Returns once the last Continue has been tapped (paywall should appear).
        """
        self.handle_consent_if_present()
        self.advance_through_onboarding(use_swipe=use_swipe)

    def advance_to_home(self, use_swipe: bool = False):
        """
        Complete the full first-launch flow and arrive at the home screen.

        Encapsulates the fresh-install sequence:
          1. Onboarding slides (advance_through_onboarding)
          2. Paywall dismiss (up to 2 rounds – first + discount paywall)
          3. Terms & Conditions "Continue" consent dialog (appears after paywalls)
          4. Email-collector safety net ("Skip for now")

        Intended for use with driver_clean where the sequence is fixed:
        onboarding → paywalls → T&C consent → home screen.
        """
        from pages.ios.paywall_page import PaywallPage  # local import avoids circularity
        logger.info("Advancing through onboarding to home screen…")
        self.advance_through_onboarding(use_swipe=use_swipe)
        paywall = PaywallPage(self.driver)
        paywall.close_paywall(max_rounds=2, drain_gdpr=False, drain_before=False)

        # Safety net A: Terms & Conditions in-app modal ("Continue") that appears
        # immediately after the paywalls close on some device states.  This is NOT
        # a native iOS alert, so dismiss_any_system_alert() cannot catch it, and
        # drain_gdpr uses ACCESSIBILITY_ID "Consent" which does not match this dialog.
        by_tc, loc_tc = LOCATORS["btn_continue"]
        for _round in range(3):
            if not self.is_visible(by_tc, loc_tc, timeout=5):
                break
            logger.info(
                "Terms & Conditions 'Continue' dialog detected (round %d) – tapping",
                _round + 1,
            )
            self.tap(by_tc, loc_tc)
            self.pause(ANIMATION_WAIT)

        # Safety net B: the email-collector screen may appear (or still be visible)
        # after close_paywall() returns.  It renders with a delay relative to the
        # last slide tap, so the earlier check in advance_through_onboarding() can
        # miss it.  A second check here with a generous timeout ensures we dismiss
        # it before the caller attempts any Tab Bar assertions.
        self._skip_email_check_if_present(timeout=5)
        logger.info("Onboarding complete – home screen reached")

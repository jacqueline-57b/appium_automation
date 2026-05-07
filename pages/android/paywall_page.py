"""
PaywallPage (Android)
---------------------
Page Object for the AI Cleaner paywall / subscription screen on Android.

Responsibilities:
  - Detecting whether the paywall is currently shown
  - Dismissing the paywall (close button, coordinate fallback, or "Continue for free")
  - Handling the Android 13+ notification permission dialog that appears after dismiss
"""
import logging

from appium.webdriver.common.appiumby import AppiumBy

from android_config import ANIMATION_WAIT, DEFAULT_WAIT
from pages.android.base_page import BasePage

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Locators
# ---------------------------------------------------------------------------
LOCATORS = {
    # ── Paywall screen ───────────────────────────────────────────────────────
    # Primary: exact text (case as seen in app)
    "lbl_paywall": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("Free trial enabled")',
    ),
    # Fallback: case-insensitive regex match
    "lbl_paywall_alt": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().textMatches("(?i)free trial.*")',
    ),
    # Second fallback: "Free Trial Enabled" (capitalized variant)
    "lbl_paywall_capitalized": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("Free Trial Enabled")',
    ),
    # Close button – on Compose builds the X icon has no text/content-desc;
    # we fall back to a coordinate tap at the top-right corner.
    "btn_close_paywall": (
        AppiumBy.ACCESSIBILITY_ID,
        "ic CloseSmall",
    ),
    # "Continue for free" CTA on the Google Play billing paywall (appears on
    # cold restarts when the app hasn't completed the trial setup handshake).
    "btn_continue_free": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("Continue for free")',
    ),

    # ── System notification permission dialog (Android 13+) ──────────────────
    # Detect via the dialog title (pure ASCII, no apostrophe issues).
    "lbl_notification_dialog": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().textContains("notifications")',
    ),
    # Deny button – tried in order; curly apostrophe U+2019 first, then regex
    "btn_deny_notifications": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("Don\u2019t allow")',   # curly apostrophe
    ),
}


class PaywallPage(BasePage):
    """Interactions for the AI Cleaner paywall screen on Android."""

    # ── Presence ──────────────────────────────────────────────────────────────

    def is_paywall_visible(self, timeout=DEFAULT_WAIT) -> bool:
        """Return True when the paywall screen is displayed."""
        # Try primary locator first
        by, loc = LOCATORS["lbl_paywall"]
        if self.is_visible(by, loc, timeout):
            logger.info("Paywall visible: True (primary locator)")
            return True
        # Fallback: capitalized variant (some app builds differ in case)
        by2, loc2 = LOCATORS["lbl_paywall_capitalized"]
        if self.is_visible(by2, loc2, timeout=3):
            logger.info("Paywall visible: True (capitalized fallback)")
            return True
        # Second fallback: regex match (case-insensitive)
        by3, loc3 = LOCATORS["lbl_paywall_alt"]
        visible = self.is_visible(by3, loc3, timeout=3)
        logger.info("Paywall visible: %s (regex fallback)", visible)
        return visible

    # ── Actions ───────────────────────────────────────────────────────────────

    def close_paywall(self):
        """
        Dismiss the paywall without subscribing.

        Tries the accessibility-ID close button first; falls back to tapping
        the top-right corner (≈93 %, 8 %) where the X button typically sits.
        Then handles the notification-permission dialog and any GDPR overlays.
        """
        by, loc = LOCATORS["btn_close_paywall"]
        if self.is_visible(by, loc, timeout=DEFAULT_WAIT):
            self.tap(by, loc)
        else:
            # Primary fallback: top-right coordinate tap where the X typically sits
            # Verified position on standard Android screen (~1080×2400 logical px)
            logger.warning(
                "Paywall close button '%s' not found – falling back to top-right tap", loc
            )
            self.tap_by_percent(0.93, 0.08)
            self.pause(2)
            # Secondary fallback: "Continue for free" CTA on billing paywalls
            if self.is_paywall_visible(timeout=3):
                logger.info("Paywall still visible – trying 'Continue for free'")
                by_cf, loc_cf = LOCATORS["btn_continue_free"]
                if self.is_visible(by_cf, loc_cf, timeout=3):
                    self.tap(by_cf, loc_cf)
                    self.pause(2)
                # Last resort: back key
                if self.is_paywall_visible(timeout=3):
                    logger.warning("Paywall persists – pressing back key")
                    self.driver.back()
                    self.pause(2)

        self.pause(2)

        # Dismiss the Android 13+ notification permission dialog if it appears.
        self._dismiss_notification_dialog_if_present(timeout=5)

        # Extra pause so the app can settle after notification denial.
        # On fresh installs the background scanner starts immediately.
        self.pause(4)

        logger.info("Paywall closed")

    def _dismiss_notification_dialog_if_present(self, timeout=10):
        """
        Dismiss the Android 13+ 'Allow notifications' permission dialog.

        Detection: look for the word "notifications" in the dialog title.
        Dismissal: tries several locator strategies for the 'Don't allow' button
        in order; falls back to pressing the device back key.
        """
        by_title, loc_title = LOCATORS["lbl_notification_dialog"]
        if not self.is_visible(by_title, loc_title, timeout=timeout):
            return   # dialog not present

        logger.info("Notification permission dialog detected – denying")

        deny_candidates = [
            # 1. Exact text with curly apostrophe (U+2019)
            LOCATORS["btn_deny_notifications"],
            # 2. Straight apostrophe variant
            (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("Don\'t allow")'),
            # 3. Regex – matches any single char between "Don" and "t allow"
            (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().textMatches("Don.t allow")'),
            # 4. Last button on the screen (Deny is always the last button)
            (AppiumBy.XPATH, '(//android.widget.Button)[last()]'),
        ]
        for by, loc in deny_candidates:
            if self.is_visible(by, loc, timeout=2):
                self.tap(by, loc)
                logger.info("Notification dialog dismissed via '%s'", loc)
                self.pause(2)
                return

        # Final fallback: press back
        logger.warning("Could not find deny button – pressing back to dismiss dialog")
        self.driver.back()
        self.pause(2)

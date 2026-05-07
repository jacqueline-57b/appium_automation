"""
HomePage (Android)
------------------
Page Object for the AI Cleaner Android home / main dashboard screen.

Home screen layout (verified via uiautomator dump):

  ┌─────────────────────────────────┐
  │  Ai Cleaner              PRO    │  ← title bar
  │                                 │
  │  To clean   0.0 MB              │  ← stats
  │  Media: 0.0MB  Available: XGB   │
  │                                 │
  │  [ Smart Clean Now  ▶ ]         │  ← main CTA
  │                                 │
  │  Photos        Contacts         │  ← section cards row 1
  │  Allow access  Allow access     │
  │                                 │
  │  Events        Compress         │  ← section cards row 2
  │                Allow access     │
  │                                 │
  │  Videos        Secret Space     │  ← section cards row 3
  │  Allow access                   │
  └─────────────────────────────────┘

Each section card may request a runtime permission when tapped.
Permission dialogs are handled with grant_permission_if_present().
"""
import logging

from appium.webdriver.common.appiumby import AppiumBy

from android_config import ANIMATION_WAIT, DEFAULT_WAIT, LONG_WAIT
from pages.android.base_page import BasePage

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Locators
# ---------------------------------------------------------------------------
LOCATORS = {
    # ── Home screen anchor ───────────────────────────────────────────────────
    "btn_smart_clean": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("Smart Clean Now")',
    ),
    # Network error overlay (shown when app can't reach backend)
    "lbl_network_error": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().textContains("No internet")',
    ),
    "btn_try_again": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("Try again")',
    ),

    # ── System dialogs (Android settings / accessibility tips) ───────────────
    # "OK" button on system tips/accessibility dialogs (e.g. Secret Space)
    "btn_system_ok": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("OK")',
    ),
    # "Cancel" on system dialogs
    "btn_system_cancel": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("Cancel")',
    ),

    # ── Android "All files access" Settings page ──────────────────────────────
    # Appears when the app requests MANAGE_EXTERNAL_STORAGE (Photos / Videos /
    # Compress sections).  The page is opened by the accessibility tip dialog.
    # Title of the Settings page
    "lbl_all_files_access": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("All files access")',
    ),
    # The row / toggle that grants all-files access.
    # XPath targets the parent View of the "Allow access to manage all files"
    # TextView – that parent View is the clickable toggle row.
    "btn_all_files_toggle": (
        AppiumBy.XPATH,
        '//android.widget.TextView[@text="Allow access to manage all files"]/..',
    ),

    # ── Secret Space PIN dialog ──────────────────────────────────────────────
    # Appears the first time Secret Space is accessed (no PIN set yet).
    # "Set PIN" starts PIN creation; "Later" skips it and enters Secret Space.
    "lbl_set_your_pin": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("Set your PIN")',
    ),
    "btn_later": (
        AppiumBy.XPATH,
        '//android.widget.TextView[@text="Later"]/..',
    ),

    # ── Section cards ────────────────────────────────────────────────────────
    "card_photos": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("Photos")',
    ),
    "card_contacts": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("Contacts")',
    ),
    "card_events": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("Events")',
    ),
    "card_compress": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("Compress")',
    ),
    "card_videos": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("Videos")',
    ),
    "card_secret_space": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("Secret Space")',
    ),

    # ── Runtime permission dialogs (Android 13+) ─────────────────────────────
    # "Allow" covers: storage, contacts, calendar, camera…
    "btn_allow": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("Allow")',
    ),
    # "Allow all the time" / "While using the app" shown for location/camera
    "btn_allow_while_using": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().textContains("While using")',
    ),
    # Android 14 granular media permission – full access (preferred)
    "btn_allow_all_photos": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().textContains("Allow access to all")',
    ),
    # Android 14 granular media permission – exact text fallback
    "btn_allow_all_photos_exact": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("Allow access to all photos")',
    ),
    # Notification permission "Allow" (same text as generic allow)

    # ── In-app "Allow access" button on section cards ─────────────────────────
    # Tapped when user hasn't yet granted permission for a section
    "btn_allow_access": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("Allow access").instance(0)',
    ),

    # ── Back / close navigation ──────────────────────────────────────────────
    # Android back button (navigate up arrow inside app)
    "btn_nav_back": (
        AppiumBy.ACCESSIBILITY_ID,
        "Navigate up",
    ),

    # ── Scan result screen ───────────────────────────────────────────────────
    # "Smart Clean Now" scan completes and shows a result/confirmation
    "btn_clean_done": (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().textContains("Clean")',
    ),
}

# Section names in display order (used for iterating in the test)
HOME_SECTIONS = [
    "card_photos",
    "card_contacts",
    "card_events",
    "card_compress",
    "card_videos",
    "card_secret_space",
]


class HomePage(BasePage):
    """Interactions for the AI Cleaner home / dashboard screen."""

    # ── Presence ──────────────────────────────────────────────────────────────

    def is_home_visible(self, timeout=LONG_WAIT) -> bool:
        """
        Return True when the home screen is displayed.

        Checks for:
          1. 'Smart Clean Now' CTA (normal loaded state)
          2. 'No internet' overlay (home was reached but backend unreachable)
        Both indicate the app has successfully passed onboarding/paywall.
        """
        # Primary: home fully loaded
        by, loc = LOCATORS["btn_smart_clean"]
        if self.is_visible(by, loc, timeout=timeout):
            logger.info("Home screen visible: True (Smart Clean Now)")
            return True
        # Secondary: home screen showed network error overlay
        by2, loc2 = LOCATORS["lbl_network_error"]
        visible = self.is_visible(by2, loc2, timeout=min(timeout, 8))
        logger.info("Home screen visible: %s (network error overlay)", visible)
        return visible

    def recover_from_network_error(self, max_retries=2) -> bool:
        """
        If the 'No internet connection' error is showing, tap 'Try again'
        and wait for the home screen to load.

        Returns True if the home screen loaded successfully after retry.
        """
        by_err, loc_err = LOCATORS["lbl_network_error"]
        by_retry, loc_retry = LOCATORS["btn_try_again"]

        for attempt in range(max_retries):
            if not self.is_visible(by_err, loc_err, timeout=3):
                break
            logger.info("Network error detected (attempt %d) – tapping Try again", attempt + 1)
            if self.is_visible(by_retry, loc_retry, timeout=3):
                self.tap(by_retry, loc_retry)
                self.pause(4)

        # Check if home loaded after retries
        by, loc = LOCATORS["btn_smart_clean"]
        loaded = self.is_visible(by, loc, timeout=8)
        logger.info("Home loaded after network retry: %s", loaded)
        return loaded

    # ── Permission dialogs ────────────────────────────────────────────────────

    def grant_permission_if_present(self, timeout=5) -> bool:
        """
        Grant any Android runtime permission dialog that is currently showing.

        Tries each known 'Allow' button text in order, most-specific first.
        Returns True if a permission dialog was found and dismissed.
        """
        for key in ("btn_allow_all_photos_exact", "btn_allow_all_photos",
                    "btn_allow_while_using", "btn_allow"):
            by, loc = LOCATORS[key]
            if self.is_visible(by, loc, timeout=timeout):
                self.tap(by, loc)
                logger.info("Granted permission via '%s'", loc)
                self.pause(1)
                return True
        return False

    def dismiss_all_permission_dialogs(self, max_rounds=4):
        """Keep granting permissions until no more dialogs appear."""
        for _ in range(max_rounds):
            if not self.grant_permission_if_present(timeout=4):
                break
        self.pause(1)

    # ── Navigation ────────────────────────────────────────────────────────────

    def go_back(self):
        """Press Android back button to return to the previous screen."""
        self.driver.back()
        self.pause(ANIMATION_WAIT)
        logger.info("Pressed Android back")

    def dismiss_system_dialog_if_present(self, timeout=3) -> bool:
        """
        Dismiss any Android system dialog (accessibility tips, settings prompts)
        by tapping OK or Cancel. Returns True if a dialog was dismissed.
        """
        for key in ("btn_system_ok", "btn_system_cancel"):
            by, loc = LOCATORS[key]
            if self.is_visible(by, loc, timeout=timeout):
                self.tap(by, loc)
                self.pause(1)
                logger.info("Dismissed system dialog via '%s'", loc)
                return True
        return False

    def handle_all_files_access_page_if_present(self, timeout=4) -> bool:
        """
        Detect and handle the Android "All files access" Settings page.

        This page appears when the app requests MANAGE_EXTERNAL_STORAGE
        (Photos, Videos, Compress sections) and the permission has not
        been pre-granted via appops.

        Flow:
          1. Detect the page via the "All files access" title
          2. Tap the toggle row ("Allow access to manage all files" parent View)
          3. Press back to return to the app

        Returns True if the page was detected and handled.
        """
        by_title, loc_title = LOCATORS["lbl_all_files_access"]
        if not self.is_visible(by_title, loc_title, timeout=timeout):
            return False

        logger.info("All Files Access Settings page detected – enabling toggle")
        by_toggle, loc_toggle = LOCATORS["btn_all_files_toggle"]
        if self.is_visible(by_toggle, loc_toggle, timeout=3):
            self.tap(by_toggle, loc_toggle)
            logger.info("All Files Access toggle enabled")
            self.pause(1)
        else:
            logger.warning("All Files Access toggle row not found – using coordinate tap fallback")
            # Fallback: tap the mid-row area (approximately y=43% of screen where
            # the 'Allow access to manage all files' row sits on a 2400px-tall screen)
            self.tap_by_percent(0.5, 0.43)
            self.pause(1)

        # Navigate back to the app
        self.driver.back()
        self.pause(2)
        logger.info("Returned from All Files Access Settings page")
        return True

    def go_back_to_home(self, max_attempts=10):
        """
        Navigate back to the home screen (Smart Clean Now visible).

        Each iteration:
          1. Dismiss any system dialog (OK / Cancel) if present
          2. Check if home is visible → return if yes
          3. Press Android back
        """
        for attempt in range(max_attempts):
            # Dismiss any system dialog that may be blocking
            self.dismiss_system_dialog_if_present(timeout=2)
            if self.is_home_visible(timeout=3):
                return
            self.go_back()
        # Last-chance recovery: try network-error retry
        self.recover_from_network_error(max_retries=1)
        if not self.is_home_visible(timeout=5):
            logger.warning("Home screen not visible after %d back presses", max_attempts)

    # ── Main CTA ──────────────────────────────────────────────────────────────

    def tap_smart_clean_now(self):
        """Tap the 'Smart Clean Now' main action button."""
        by, loc = LOCATORS["btn_smart_clean"]
        self.tap(by, loc)
        self.pause(ANIMATION_WAIT)
        logger.info("Tapped Smart Clean Now")
        # Grant any storage / media permission that pops up
        self.dismiss_all_permission_dialogs()

    # ── Section cards ─────────────────────────────────────────────────────────

    def _tap_section(self, section_key: str):
        """
        Tap a home screen section card, grant any permission dialogs,
        then navigate back to home.

        Secret Space gets special treatment: it opens a PIN/security setup
        wizard on first launch that may not respond to normal back-navigation,
        so we tap back immediately after the section loads.
        """
        by, loc = LOCATORS[section_key]
        section_name = loc.split('"')[1]   # extract display name from UiSelector

        if not self.is_visible(by, loc, timeout=DEFAULT_WAIT):
            logger.warning("Section '%s' not visible – skipping", section_name)
            return

        logger.info("Tapping section: %s", section_name)
        self.tap(by, loc)
        self.pause(ANIMATION_WAIT)

        # Secret Space first access: shows "Set your PIN" dialog.
        # Back button does NOT dismiss this dialog; tap "Later" to skip PIN
        # setup and enter the Secret Space main screen, then press back to home.
        if section_key == "card_secret_space":
            logger.info("Secret Space: waiting for PIN dialog…")
            by_pin, loc_pin = LOCATORS["lbl_set_your_pin"]
            by_later, loc_later = LOCATORS["btn_later"]
            if self.is_visible(by_pin, loc_pin, timeout=6):
                logger.info("Secret Space: PIN dialog detected – tapping 'Later'")
                if self.is_visible(by_later, loc_later, timeout=3):
                    self.tap(by_later, loc_later)
                else:
                    # Fallback: tap by coordinate (center of "Later" text area)
                    logger.warning("'Later' parent not found – using coordinate tap")
                    self.tap_by_percent(0.86, 0.565)
                self.pause(1)
            else:
                logger.warning("Secret Space: PIN dialog not found after 6s – pressing back")
            self.go_back_to_home(max_attempts=5)
            logger.info("Returned to home after section: %s", section_name)
            return

        # First pass: grant any standard runtime permission dialogs
        self.dismiss_all_permission_dialogs(max_rounds=4)

        # Dismiss any accessibility tip dialog ("Tip: Find Ai Cleaner…" → OK)
        self.dismiss_system_dialog_if_present(timeout=4)

        # If the accessibility tip opened the "All files access" Settings page,
        # enable the toggle and navigate back to the app.
        self.handle_all_files_access_page_if_present(timeout=4)

        # Second pass: catch any delayed permission dialogs
        self.pause(1)
        self.dismiss_all_permission_dialogs(max_rounds=2)
        self.dismiss_system_dialog_if_present(timeout=2)

        # Wait a moment for the sub-screen to settle, then go back
        self.pause(2)
        self.go_back_to_home()
        logger.info("Returned to home after section: %s", section_name)

    def tap_all_sections(self):
        """
        Tap every home screen section card in order.
        Grants any permission dialogs and returns to home after each.
        """
        for section_key in HOME_SECTIONS:
            self._tap_section(section_key)
            # Small pause between sections
            self.pause(1)
        logger.info("Tapped all home screen sections")

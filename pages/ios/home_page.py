"""
HomePage (iOS)
--------------
Page Object for the AI Cleaner main home / dashboard screen on iOS.

Responsibilities:
  - Detecting whether the home screen (Tab Bar) is visible
  - Navigating to feature sections via the bottom tab bar
  - Tapping home-screen interactive elements (segment tabs, category cards,
    AI Smart Clean button, Manage Access)
  - Tapping More-tab feature rows (Contacts, Events, Secret Space, Email Check)
  - Handling iOS permission alerts triggered from any of the above
"""
import logging
import time

from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import (
    NoAlertPresentException,
    TimeoutException,
    WebDriverException,
)

from ios_config import LONG_WAIT
from pages.ios.base_page import BasePage

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Locators  (verified against live app page source)
# ---------------------------------------------------------------------------
LOCATORS = {
    # ── Tab bar presence check ────────────────────────────────────────────────
    "tab_bar": (AppiumBy.ACCESSIBILITY_ID, "Tab Bar"),

    # ── Bottom tab bar items ──────────────────────────────────────────────────
    # Tab order: Cleaning · Email · Boost · Compress · More
    "tab_cleaning": (AppiumBy.ACCESSIBILITY_ID, "Cleaning"),
    "tab_email":    (AppiumBy.ACCESSIBILITY_ID, "Email"),
    "tab_boost":    (AppiumBy.ACCESSIBILITY_ID, "Boost"),
    "tab_compress": (AppiumBy.ACCESSIBILITY_ID, "Compress"),
    "tab_more":     (AppiumBy.ACCESSIBILITY_ID, "More"),

    # ── Home (Cleaning) tab ───────────────────────────────────────────────────

    # Photo-access grant CTA (visible only when app has limited photo access).
    # The tap itself completes the permission upgrade — no Settings navigation.
    "btn_manage_access": (
        AppiumBy.XPATH,
        "//*[contains(@label,'Manage') and contains(@label,'ccess')"
        " or contains(@label,'Grant Access')]",
    ),

    # Segmented content-filter tabs  (Photos / Videos / Contacts).
    # These switch the category cards shown below; they do NOT navigate away.
    "seg_photos":   (AppiumBy.ACCESSIBILITY_ID, "Photos"),
    "seg_videos":   (AppiumBy.ACCESSIBILITY_ID, "Videos"),
    "seg_contacts": (AppiumBy.ACCESSIBILITY_ID, "Contacts"),

    # AI Smart Clean CTA (large blue button on the Storage card)
    "btn_ai_smart_clean": (AppiumBy.ACCESSIBILITY_ID, "AI Smart Clean"),

    # Photo analysis category cards.
    # Labels include dynamic counts ("Similar (264)") so we match by prefix.
    "card_similar":     (AppiumBy.XPATH,
                         "//*[starts-with(@label,'Similar') or starts-with(@name,'Similar')]"),
    "card_duplicate":   (AppiumBy.XPATH,
                         "//*[starts-with(@label,'Duplicate') or starts-with(@name,'Duplicate')]"),
    "card_screenshots": (AppiumBy.XPATH,
                         "//*[starts-with(@label,'Screenshots') or starts-with(@name,'Screenshots')]"),

    # ── More tab feature rows ─────────────────────────────────────────────────
    # "Contacts" shares the same accessibility ID as seg_contacts (context-safe:
    # when we are on the More tab the home segment is not in the hierarchy).
    "card_contacts":     (AppiumBy.ACCESSIBILITY_ID, "Contacts"),
    "card_events":       (AppiumBy.ACCESSIBILITY_ID, "Events"),
    "card_secret_space": (AppiumBy.ACCESSIBILITY_ID, "Secret Space"),
    "card_email_check":  (AppiumBy.ACCESSIBILITY_ID, "Email Check"),
}


class HomePage(BasePage):
    """Interactions for the AI Cleaner home screen and post-onboarding navigation."""

    # ── Presence ──────────────────────────────────────────────────────────────

    def is_home_visible(self, timeout=LONG_WAIT) -> bool:
        """Return True when the home screen Tab Bar is visible."""
        by, loc = LOCATORS["tab_bar"]
        visible = self.is_visible(by, loc, timeout=timeout)
        logger.info("Home screen visible: %s", visible)
        return visible

    # ── Bottom-tab navigation ─────────────────────────────────────────────────

    def tap_tab(self, tab_key: str, timeout: int = 5) -> bool:
        """Tap a bottom tab bar item by LOCATORS key.

        Returns True if the tap succeeded, False if the element was not found.
        Non-fatal so callers can decide whether to assert or log a warning.
        """
        by, loc = LOCATORS[tab_key]
        try:
            self.tap(by, loc, timeout=timeout)
            self.pause(1)
            logger.info("Tapped tab: %s", tab_key)
            return True
        except TimeoutException:
            logger.warning("Tab not found: %s  (%s, %r)", tab_key, by, loc)
            return False

    def tap_home_tab(self, timeout: int = 5) -> bool:
        """Return to the Cleaning (home) tab.

        If the Cleaning tab is not immediately reachable (e.g. a full-screen
        view is covering the tab bar), navigates back once before retrying.
        """
        if self.tap_tab("tab_cleaning", timeout=timeout):
            return True

        logger.info("tap_home_tab: Cleaning tab not found – navigating back and retrying")
        self.navigate_back()

        if self.tap_tab("tab_cleaning", timeout=timeout):
            return True

        # XPath fallback in case the accessibility ID differs in this build
        try:
            self.tap(
                AppiumBy.XPATH,
                "//*[contains(@label,'Cleaning') or contains(@name,'Cleaning')]"
                "[ancestor::*[@name='Tab Bar']]",
                timeout=timeout,
            )
            self.pause(1)
            logger.info("Returned to home tab via XPath fallback")
            return True
        except TimeoutException:
            logger.warning("Could not return to home tab – element not found")
            return False

    # ── Permission alert handling ─────────────────────────────────────────────

    def dismiss_any_system_alert(self, timeout: int = 3) -> bool:
        """Dismiss an iOS system permission alert if one is present.

        Tries the most-permissive button label first so permissions are granted.
        Returns True if an alert was dismissed.
        """
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                alert = self.driver.switch_to.alert
                text  = (alert.text or "")[:80]
                logger.info("System alert detected: %r – accepting", text)
                for label in ("Allow Full Access", "Allow While Using App", "Allow", "Continue", "OK"):
                    try:
                        self.driver.execute_script(
                            "mobile: alert", {"action": "accept", "buttonLabel": label}
                        )
                        logger.info("Alert accepted via button '%s'", label)
                        return True
                    except WebDriverException:
                        continue
                alert.accept()
                logger.info("Alert accepted via alert.accept()")
                return True
            except (NoAlertPresentException, WebDriverException):
                time.sleep(0.3)
        return False

    def allow_calendar_permission_if_present(self, timeout: int = 8) -> bool:
        """Allow iOS calendar permission if a native alert is shown.

        Delegates to ``dismiss_any_system_alert`` which handles all
        "Allow Full Access" / "Allow" style dialogs.
        """
        granted = self.dismiss_any_system_alert(timeout=timeout)
        if granted:
            logger.info("Calendar permission accepted")
        else:
            logger.info("No calendar permission alert within %ss", timeout)
        return granted

    # ── Home tab: interactive elements ────────────────────────────────────────

    def dismiss_fullscreen_and_return_home(self, timeout: int = 10) -> bool:
        """Close any fullscreen paywall or scan modal that may cover the Tab Bar.

        After tapping the Cleaning tab, background photo analysis may have
        finished and triggered a scan-results or paywall screen that covers
        the Tab Bar.  This method:

          1. Waits briefly for any transition animation.
          2. Attempts to close a paywall via the ``ic CloseSmall`` button.
          3. If the Tab Bar is still hidden, performs a ``navigate_back()``.
          4. Returns whether the home screen is now visible.

        Intended to be called immediately after ``tap_home_tab()``.
        """
        self.pause(1)
        # Attempt to close paywall (most common cause on fresh installs)
        try:
            self.tap(AppiumBy.ACCESSIBILITY_ID, "ic CloseSmall", timeout=4)
            logger.info("dismiss_fullscreen_and_return_home: closed paywall via ic CloseSmall")
            self.pause(1)
        except TimeoutException:
            pass  # no paywall present

        # Second attempt: navigate back if Tab Bar is still hidden
        if not self.is_home_visible(timeout=3):
            logger.info("dismiss_fullscreen_and_return_home: Tab Bar hidden – navigating back")
            self.navigate_back()
            self.pause(1)

        return self.is_home_visible(timeout=timeout)

    def tap_photo_segment(self, label: str) -> bool:
        """Tap a content-filter segment tab on the home Cleaning screen.

        *label* is one of ``"Photos"``, ``"Videos"``, or ``"Contacts"``.
        These tabs switch the category cards shown below — the app does NOT
        navigate away from the home screen.

        Returns True if tapped, False (with a warning) if not found.
        """
        try:
            self.tap(AppiumBy.ACCESSIBILITY_ID, label, timeout=5)
            self.pause(0.8)
            logger.info("Tapped photo segment tab: '%s'", label)
            return True
        except TimeoutException:
            logger.warning("Photo segment tab not found: '%s'", label)
            return False

    def tap_ai_smart_clean(self) -> None:
        """Tap the 'AI Smart Clean' button on the home screen.

        Handles a paywall if one opens (closes it via the 'ic CloseSmall'
        button).  If any other full-screen view opens, navigates back to home.
        Safe to call while analysis is still running.
        """
        try:
            self.tap(*LOCATORS["btn_ai_smart_clean"], timeout=5)
            logger.info("Tapped AI Smart Clean")
        except TimeoutException:
            logger.warning("AI Smart Clean button not found – skipping")
            return
        self.pause(2)

        # Close paywall if it opened
        try:
            self.tap(AppiumBy.ACCESSIBILITY_ID, "ic CloseSmall", timeout=3)
            logger.info("Closed paywall after AI Smart Clean tap")
            self.pause(1)
        except TimeoutException:
            pass  # no paywall — button may have triggered inline scan

        # Navigate back to home if a new screen has opened
        if not self.is_home_visible(timeout=2):
            self.navigate_back()
            self.pause(1)

    def tap_photo_category(self, name: str) -> bool:
        """Tap a photo analysis category card by its label prefix.

        *name* is the start of the card label: ``"Similar"``, ``"Duplicate"``,
        ``"Blurry"``, or ``"Screenshots"``.  The full label includes a dynamic
        count ("Similar (264)") so matching uses a prefix XPath.

        Returns True if tapped.  Returns False (non-fatal) when the card is not
        found — this can happen when analysis is still running or the count is
        zero and the card is non-interactive.
        """
        locator_key = f"card_{name.lower()}"
        by, loc = LOCATORS.get(
            locator_key,
            (AppiumBy.XPATH,
             f"//*[starts-with(@label,'{name}') or starts-with(@name,'{name}')]"),
        )
        try:
            self.tap(by, loc, timeout=5)
            self.pause(1.5)
            logger.info("Tapped photo category card: '%s'", name)
            return True
        except TimeoutException:
            logger.warning("Photo category card not found: '%s' – may still be loading", name)
            return False

    # ── More tab: feature rows ────────────────────────────────────────────────

    def tap_events(self, timeout: int = 10) -> None:
        """Navigate More tab → Events feature row."""
        logger.info("Navigating to More tab → Events")
        self.tap(*LOCATORS["tab_more"], timeout=5)
        self.pause(1)
        try:
            self.tap(*LOCATORS["card_events"], timeout=timeout)
            logger.info("Tapped Events row via ACCESSIBILITY_ID")
        except TimeoutException:
            self.tap(
                AppiumBy.XPATH,
                "//*[contains(@name,'Events') or contains(@label,'Events')]",
                timeout=timeout,
            )
            logger.info("Tapped Events row via XPath fallback")

    def tap_more_item(self, locator_key: str, label: str,
                      permission_timeout: int = 8) -> bool:
        """Tap a More-tab feature row and dismiss any permission alert.

        Assumes the More tab is already visible.  Waits for the sub-screen to
        load, grants any system permission dialog, then returns.  The caller is
        responsible for calling ``navigate_back()`` afterwards.

        Returns True if the row was found and tapped.
        """
        by, loc = LOCATORS[locator_key]
        try:
            self.tap(by, loc, timeout=8)
            logger.info("Tapped More item: %s", label)
        except TimeoutException:
            logger.warning("More item not found: %s  (%s, %r)", label, by, loc)
            return False
        self.pause(0.5)
        self.dismiss_any_system_alert(timeout=permission_timeout)
        return True

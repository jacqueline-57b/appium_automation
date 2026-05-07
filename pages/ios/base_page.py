"""
BasePage (iOS)
--------------
Shared helper methods used by every iOS Page Object.
"""
import time
import logging

from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import (
    NoSuchElementException,
    TimeoutException,
)
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from ios_config import DEFAULT_WAIT, LONG_WAIT

logger = logging.getLogger(__name__)


class BasePage:
    def __init__(self, driver):
        self.driver = driver
        # Set by close_paywall() when a native permission alert is accepted.
        # The test reads this to get an accurate t=0 for the analysis timer.
        self.last_permission_grant_time: float | None = None

    # ── Waits ──────────────────────────────────────────────────────────────────

    def wait_for(self, by, locator, timeout=DEFAULT_WAIT):
        """Wait until an element is visible and return it."""
        return WebDriverWait(self.driver, timeout).until(
            EC.visibility_of_element_located((by, locator))
        )

    def wait_for_clickable(self, by, locator, timeout=DEFAULT_WAIT):
        """Wait until an element is clickable and return it."""
        return WebDriverWait(self.driver, timeout).until(
            EC.element_to_be_clickable((by, locator))
        )

    def is_visible(self, by, locator, timeout=3) -> bool:
        """Return True if element is visible within *timeout* seconds."""
        try:
            WebDriverWait(self.driver, timeout).until(
                EC.visibility_of_element_located((by, locator))
            )
            return True
        except (NoSuchElementException, TimeoutException):
            return False

    # ── Actions ────────────────────────────────────────────────────────────────

    def tap(self, by, locator, timeout=DEFAULT_WAIT):
        """Find element, wait until clickable, then tap."""
        element = self.wait_for_clickable(by, locator, timeout)
        element.click()
        logger.info("Tapped: [%s] %s", by, locator)
        return element

    def swipe_left(self):
        """Swipe left (next screen) using the full screen width."""
        size = self.driver.get_window_size()
        start_x = int(size["width"] * 0.85)
        end_x   = int(size["width"] * 0.15)
        y       = int(size["height"] * 0.50)
        self.driver.swipe(start_x, y, end_x, y, duration=400)
        logger.info("Swiped left")

    def pause(self, seconds=1.5):
        time.sleep(seconds)

    def navigate_back(self) -> None:
        """Navigate back in the iOS navigation stack.

        IMPORTANT: ``driver.back()`` is intentionally NOT used here.  On iOS the
        XCUITest driver maps ``back()`` to the hardware home button which
        backgrounds the app rather than popping the view controller.

        Strategy order:
          1. App-specific back-icon button  (accessibility ID "ic back" / "ic Back")
          2. Navigation bar Back button     (XPath – first button in any nav bar)
          3. Element with label/name "Back"
          4. Left-edge swipe gesture        (iOS interactive pop gesture)
        """
        # Strategy 1: app-specific back icon (AI Cleaner uses "ic back")
        for acc_id in ("ic back", "ic Back"):
            try:
                self.tap(AppiumBy.ACCESSIBILITY_ID, acc_id, timeout=3)
                self.pause(1)
                logger.info("Navigated back via accessibility ID '%s'", acc_id)
                return
            except Exception:
                continue

        # Strategy 2 & 3: navigation bar back button variants
        back_xpaths = (
            "//XCUIElementTypeNavigationBar//XCUIElementTypeButton[1]",
            "//*[@name='Back' or @label='Back' or @name='back' or @label='back']",
        )
        for xpath in back_xpaths:
            try:
                self.tap(AppiumBy.XPATH, xpath, timeout=3)
                self.pause(1)
                logger.info("Navigated back via navigation bar Back button")
                return
            except Exception:
                continue

        # Strategy 4: left-edge swipe (iOS interactive pop gesture)
        size = self.driver.get_window_size()
        mid_y = size["height"] // 2
        self.driver.swipe(5, mid_y, size["width"] // 2, mid_y, duration=350)
        self.pause(1)
        logger.info("Navigated back via left-edge swipe gesture")

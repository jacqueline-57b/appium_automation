"""
BasePage (Android)
------------------
Shared helper methods used by every Android Page Object.

Key differences from iOS BasePage:
  - tap_by_percent()  uses driver.tap() with absolute coords (for paywall close)
  - swipe_left()      same W3C swipe, works on Android too
"""
import time
import logging

from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from android_config import DEFAULT_WAIT, LONG_WAIT

logger = logging.getLogger(__name__)


class BasePage:
    def __init__(self, driver):
        self.driver = driver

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

    def tap_by_percent(self, x_pct: float, y_pct: float):
        """
        Tap at a screen-percentage coordinate.
        Useful when close buttons have no stable locator
        (e.g. paywall X button at ~95%, 5%).
        """
        size = self.driver.get_window_size()
        x = int(size["width"]  * x_pct)
        y = int(size["height"] * y_pct)
        self.driver.tap([(x, y)])
        logger.info("Tapped at (%.0f%%, %.0f%%) → (%d, %d)", x_pct * 100, y_pct * 100, x, y)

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

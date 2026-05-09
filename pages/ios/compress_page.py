"""
CompressPage (iOS)
------------------
Page Object for the AI Cleaner Compress feature on iOS.

Responsibilities:
  - Detecting whether the Compress screen is loaded
  - Tapping the Photos compression card
  - Selecting photos from the photo grid
  - Tapping the compress action button
  - Detecting the Quality Selector screen
"""
import logging
import time

from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import (
    StaleElementReferenceException,
    TimeoutException,
    WebDriverException,
)

from ios_config import DEFAULT_WAIT, LONG_WAIT
from pages.ios.base_page import BasePage

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Locators
# All locators below are ⚠️ unverified (WDA not configured at design time).
# Runner will fix on first execution if any locator mismatches.
# ---------------------------------------------------------------------------
LOCATORS = {
    # ── Compress screen presence ──────────────────────────────────────────────
    # Navigation bar title; covers any build variant that contains "Compress"
    "lbl_screen_title": (
        AppiumBy.XPATH,
        "//XCUIElementTypeNavigationBar//*"
        "[contains(@name,'Compress') or contains(@label,'Compress')]",
    ),

    # ── Compress type selector cards ──────────────────────────────────────────
    # "Photos" card — tapping this opens the photo selection grid.
    # NOTE: The home screen also has a "Photos" segment tab, but that element
    # is not in the view hierarchy when the Compress screen is active.
    "card_photos": (AppiumBy.ACCESSIBILITY_ID, "Photos"),

    # ── Photo selection grid ──────────────────────────────────────────────────
    # Generic cell locator — works for UICollectionViewCell / XCUIElementTypeCell
    "cell_photo_item": (AppiumBy.XPATH, "//XCUIElementTypeCell"),

    # ── Compress action button ────────────────────────────────────────────────
    # The button label is dynamic: "Compress N Photos" or "Compress N Videos".
    # Use contains() to match any count variant, and exclude the nav-bar title
    # and tab bar item (both named "Compress" exactly, not "Compress N Photos").
    "btn_compress_action": (
        AppiumBy.XPATH,
        "//XCUIElementTypeButton["
        "  (contains(@label,'Compress') and contains(@label,'Photo'))"
        "  or (contains(@label,'Compress') and contains(@label,'Video'))"
        "  or @label='Start' or @name='Start'"
        "  or @label='Next'  or @name='Next'"
        "]",
    ),

    # ── Quality Selector screen ───────────────────────────────────────────────
    # Broad XPath to catch any quality-related label variant across builds
    "lbl_quality_selector": (
        AppiumBy.XPATH,
        "//*[contains(@name,'Quality') or contains(@label,'Quality')]",
    ),
}


class CompressPage(BasePage):
    """Interactions for the AI Cleaner Compress feature screen."""

    # ── Presence ──────────────────────────────────────────────────────────────

    def is_compress_screen_visible(self, timeout: int = 10) -> bool:
        """Return True when the Compress screen navigation bar title is visible."""
        by, loc = LOCATORS["lbl_screen_title"]
        visible = self.is_visible(by, loc, timeout=timeout)
        logger.info("Compress screen visible: %s", visible)
        return visible

    # ── Compress type selection ───────────────────────────────────────────────

    def _dismiss_interstitial_if_present(self, wait_for_close_btn: float = 25.0) -> bool:
        """Dismiss a MAX/AppLovin interstitial ad if it is covering the screen.

        When the Compress tab is tapped for the first time the app may show a
        full-screen interstitial ad (MAX SDK).  The close button appears after a
        countdown (typically 5–15 s for test ads).

        Known elements to IGNORE (part of the ad creative or AppLovin SDK):
          - "ic setting new"  — AppLovin ⓘ privacy icon (opens App Store overlay)
          - "Open Store"      — ad CTA button

        Strategy:
          1. Poll for a small XCUIElementTypeButton that is NOT a known nav/ad
             element.  No y-axis restriction — the close button may be anywhere.
          2. If found, tap it and return True.
          3. After the deadline, fall back to coordinate taps at the top-right and
             top-left corners (common MAX close-button positions on iPhone XR).

        Returns True if a close tap was attempted, False if no candidate was found.
        """
        _EXCLUDED_LABELS = frozenset({
            "Open Store",
            "ic setting new",   # AppLovin privacy/info icon — opens App Store
            "Compress", "Photos", "Email", "Boost", "More", "Cleaning", "Back",
            "ic CloseSmall", "Done",
        })
        deadline = time.monotonic() + wait_for_close_btn
        while time.monotonic() < deadline:
            try:
                btns = self.driver.find_elements(AppiumBy.CLASS_NAME, "XCUIElementTypeButton")
                for btn in btns:
                    name = (btn.get_attribute("name") or "").strip()
                    if name in _EXCLUDED_LABELS:
                        continue
                    btn_w = btn.size.get("width", 0)
                    btn_h = btn.size.get("height", 0)
                    # Close button: small square-ish button, max 80×80 px
                    if 0 < btn_w <= 80 and 0 < btn_h <= 80:
                        y_pos = btn.location.get("y", 0)
                        logger.info(
                            "Interstitial close button candidate: name=%r y=%d size=%dx%d – tapping",
                            name, y_pos, btn_w, btn_h,
                        )
                        btn.click()
                        self.pause(0.5)
                        return True
            except (WebDriverException, StaleElementReferenceException):
                pass
            self.pause(0.5)

        # Coordinate-tap fallback: try top-right then top-left (common MAX positions)
        win_size = self.driver.get_window_size()
        w, h = win_size["width"], win_size["height"]
        for tap_x, tap_y, label in [
            (int(w * 0.92), int(h * 0.08),  "top-right"),
            (int(w * 0.08), int(h * 0.08),  "top-left"),
            (int(w * 0.92), int(h * 0.16),  "top-right-lower"),
        ]:
            logger.info("Interstitial fallback coordinate tap at (%d, %d) [%s]", tap_x, tap_y, label)
            try:
                self.driver.execute_script("mobile: tap", {"x": tap_x, "y": tap_y})  # fallback
                self.pause(0.5)
            except WebDriverException as exc:
                logger.warning("Coordinate tap [%s] failed: %s", label, exc)
        return False

    def tap_photos_card(self) -> None:
        """Tap the 'Photos' compression type card on the Compress screen."""
        by, loc = LOCATORS["card_photos"]
        # Fast path: Photos card is immediately clickable (no ad covering screen)
        if not self.is_visible(by, loc, timeout=5):
            # A full-screen MAX interstitial ad may be blocking the Compress screen.
            # Wait for the close button (appears after a countdown) then tap it.
            logger.info("Photos card not immediately visible – checking for interstitial ad")
            self._dismiss_interstitial_if_present(wait_for_close_btn=25)
        self.wait_for_clickable(*LOCATORS["card_photos"], timeout=15)
        self.tap(*LOCATORS["card_photos"])
        self.pause(1)
        logger.info("Tapped Photos compress card")

    # ── Photo selection ───────────────────────────────────────────────────────

    def select_photos(self, count: int = 2) -> None:
        """Select *count* photos from the photo selection grid.

        Waits for the first photo cell to appear, then taps the first *count*
        cells using ``mobile: tap`` (consistent with project tap convention).
        """
        # Wait for photo grid to load
        self.wait_for(*LOCATORS["cell_photo_item"], timeout=15)
        self.pause(0.5)  # allow collection view to settle

        cells = self.driver.find_elements(*LOCATORS["cell_photo_item"])
        to_select = cells[:count]

        if not to_select:
            logger.warning("select_photos: no photo cells found (count requested: %d)", count)
            return

        for i, cell in enumerate(to_select):
            try:
                # Standard W3C click — preferred over mobile:tap which now requires x,y
                cell.click()
                logger.info("Selected photo %d/%d", i + 1, count)
                self.pause(0.3)
            except (WebDriverException, StaleElementReferenceException):
                # Fallback: compute centre coordinates and use mobile:tap with x,y
                try:
                    loc = cell.location
                    sz = cell.size
                    tap_x = int(loc["x"] + sz["width"] / 2)
                    tap_y = int(loc["y"] + sz["height"] / 2)
                    self.driver.execute_script("mobile: tap", {"x": tap_x, "y": tap_y})
                    logger.info("Selected photo %d/%d (coordinate fallback)", i + 1, count)
                    self.pause(0.3)
                except (WebDriverException, StaleElementReferenceException) as exc:
                    logger.warning("select_photos: could not tap cell %d — %s", i + 1, exc)

    # ── Compress action ───────────────────────────────────────────────────────

    def tap_compress_button(self) -> None:
        """Tap the compress action button to proceed to the Quality Selector."""
        self.wait_for_clickable(*LOCATORS["btn_compress_action"], timeout=10)
        self.tap(*LOCATORS["btn_compress_action"])
        self.pause(1.0)
        logger.info("Tapped compress action button")

    # ── Quality Selector ──────────────────────────────────────────────────────

    def is_quality_selector_visible(self, timeout: int = 15) -> bool:
        """Return True when the Quality Selector screen is visible."""
        by, loc = LOCATORS["lbl_quality_selector"]
        visible = self.is_visible(by, loc, timeout=timeout)
        logger.info("Quality Selector screen visible: %s", visible)
        return visible

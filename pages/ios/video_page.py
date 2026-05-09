"""
VideoPage (iOS)
---------------
Page Object for the AI Cleaner Videos feature on iOS.

Covers two screens:

1. **Section grid** (Screen Recordings, Short Recordings, etc.)
   - Grid of video thumbnail cells
   - Each cell has:
     • ``ic preview video`` button (top-left, blue arrows icon) — opens Preview
     • checkbox button (bottom-right):
         name is ALWAYS ``'ic unselected'`` regardless of visual state.
         Use ``get_attribute("selected")`` to check state:
           'false' = unchecked  |  'true' = checked (value='1', traits='Selected,Button')

2. **Preview carousel screen** (opened via ``ic preview video``)
   - Nav bar title: "Preview",  top-right: "Select All"
   - CollectionView[1] (XPath): large full-width card carousel (one card visible at a time)
   - CollectionView[2] (XPath): small page-dot indicator strip
   - Each carousel card has:
     • ``ic preview video`` (top-left)
     • ``ic play`` (centre)
     • checkbox button (bottom-right) — same naming rule as grid checkbox above

Verified against live app (AI Cleaner, iOS 18, iPhone XR) on 2026-05-08.
"""
import logging

from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from ios_config import DEFAULT_WAIT
from pages.ios.base_page import BasePage

logger = logging.getLogger(__name__)

# ── Locators ──────────────────────────────────────────────────────────────────

LOCATORS = {
    # ── Videos home — section cards ──────────────────────────────────────────
    # Labels include dynamic count+size: "Screen Recordings (208), 5.3GB"
    # Match by name prefix so they survive count/size changes.
    "section_screen_recordings": (
        AppiumBy.XPATH,
        "//XCUIElementTypeButton[starts-with(@name,'Screen Recordings')]",
    ),
    "section_short_recordings": (
        AppiumBy.XPATH,
        "//XCUIElementTypeButton[starts-with(@name,'Short Recordings')]",
    ),
    "section_duplicate": (
        AppiumBy.XPATH,
        "//XCUIElementTypeButton[starts-with(@name,'Duplicate')]",
    ),

    # ── Section grid — cell-level elements ───────────────────────────────────
    # All XCUIElementTypeCell elements in the current grid.
    "grid_cells": (AppiumBy.XPATH, "//XCUIElementTypeCell"),

    # Used with find_element() scoped to a single cell element:
    #   cell.find_element(*LOCATORS["cell_preview_icon"])
    #
    # • ic preview video — blue circular arrows icon, top-left.
    #   Tapping this opens the Preview carousel screen.
    #
    # • cell_checkbox — the selection checkbox, bottom-right.
    #   ⚠️  The button name is ALWAYS 'ic unselected' in both selected and
    #   unselected states (app accessibility bug / design choice).
    #   To determine the current state use get_attribute("selected"):
    #     'false' → video NOT selected
    #     'true'  → video IS selected  (value='1', traits includes 'Selected')
    "cell_preview_icon": (AppiumBy.ACCESSIBILITY_ID, "ic preview video"),
    "cell_checkbox":     (AppiumBy.ACCESSIBILITY_ID, "ic unselected"),

    # ── Preview carousel screen ───────────────────────────────────────────────
    # Unique signal for "are we on the Preview screen?":
    # "Start Swiping" button appears ONLY on the Preview screen (not on the
    # section grid or any other screen).  The "Select All" nav-bar button is
    # present on BOTH screens, so it is NOT a reliable differentiator.
    "preview_screen_signal": (AppiumBy.ACCESSIBILITY_ID, "Start Swiping"),

    # Checkbox in the FIRST visible card of the preview carousel.
    #
    # Layout (verified 2026-05-08):
    #   CollectionView[1] (XPath 1-indexed) = large card carousel at y≈122, h≈501
    #   CollectionView[2] (XPath 1-indexed) = page-dot strip at y≈633, h≈52
    #
    # Same naming rule: button name is ALWAYS 'ic unselected'.
    # Check get_attribute("selected") for the actual state.
    "preview_card_checkbox": (
        AppiumBy.XPATH,
        "(//XCUIElementTypeCollectionView)[1]"
        "//XCUIElementTypeCell[1]"
        "//XCUIElementTypeButton[@name='ic unselected']",
    ),

    # ── Bottom action buttons ─────────────────────────────────────────────────
    "btn_clean_videos": (
        AppiumBy.XPATH,
        "//XCUIElementTypeButton[contains(@name,'Clean') and contains(@name,'video')]",
    ),
    "btn_start_swiping": (AppiumBy.ACCESSIBILITY_ID, "Start Swiping"),
}


# ── Page Object ───────────────────────────────────────────────────────────────

class VideoPage(BasePage):
    """Interactions for the AI Cleaner Videos section grid and Preview carousel."""

    # ── Section navigation ────────────────────────────────────────────────────

    def tap_section(self, section_key: str, timeout: int = DEFAULT_WAIT) -> bool:
        """Tap a video section card on the Videos home screen.

        *section_key* must be a key in LOCATORS — e.g. ``"section_screen_recordings"``.

        Returns True if the section was found and tapped.  Returns False (non-fatal)
        when the section is not visible (e.g. zero items, still loading).
        """
        by, loc = LOCATORS[section_key]
        try:
            self.tap(by, loc, timeout=timeout)
            self.pause(2)
            logger.info("Tapped video section: %s", section_key)
            return True
        except TimeoutException:
            logger.warning("Video section not found: %s  (%s, %r)", section_key, by, loc)
            return False

    # ── Section grid helpers ──────────────────────────────────────────────────

    def get_video_cells(self, timeout: int = DEFAULT_WAIT):
        """Return all XCUIElementTypeCell elements currently visible in the grid.

        Waits up to *timeout* seconds for at least one cell to appear.
        Returns an empty list if no cells are found.
        """
        by, loc = LOCATORS["grid_cells"]
        try:
            WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located((by, loc))
            )
        except TimeoutException:
            logger.warning("No grid cells found within %ds", timeout)
            return []
        return self.driver.find_elements(by, loc)

    def _get_cell_checkbox(self, cell):
        """Return the checkbox button element within *cell*, or None if not found."""
        try:
            return cell.find_element(*LOCATORS["cell_checkbox"])
        except NoSuchElementException:
            return None

    def select_video_in_grid(self, cell_index: int = 0) -> bool:
        """Tap the checkbox of a grid cell to select the video.

        The checkbox button name is always 'ic unselected' regardless of state.
        This method taps it to TOGGLE selection (unchecked → checked).

        Returns True on success.  Returns False (non-fatal) when:
          - *cell_index* is out of range, or
          - the cell has no checkbox button (unexpected cell structure).
        """
        cells = self.get_video_cells()
        if cell_index >= len(cells):
            logger.warning(
                "select_video_in_grid: index %d out of range (found %d cells)",
                cell_index, len(cells),
            )
            return False

        cell = cells[cell_index]
        checkbox = self._get_cell_checkbox(cell)
        if checkbox is None:
            logger.warning("Grid cell[%d]: checkbox button not found", cell_index)
            return False

        checkbox.click()
        self.pause(0.8)
        logger.info("Grid cell[%d]: tapped checkbox", cell_index)
        return True

    def is_video_selected_in_grid(self, cell_index: int = 0) -> bool:
        """Return True if the grid cell at *cell_index* has its checkbox selected.

        Uses ``get_attribute("selected") == 'true'`` because the button name
        never changes between selected and unselected states.

        Re-fetches cells each call to avoid stale references.
        """
        cells = self.get_video_cells()
        if cell_index >= len(cells):
            return False
        cell = cells[cell_index]
        checkbox = self._get_cell_checkbox(cell)
        if checkbox is None:
            return False
        selected_attr = checkbox.get_attribute("selected")
        logger.info(
            "Grid cell[%d] checkbox selected attribute: %r", cell_index, selected_attr
        )
        return selected_attr == "true"

    # ── Preview carousel navigation ───────────────────────────────────────────

    def open_video_preview(self, cell_index: int = 0) -> bool:
        """Tap the 'ic preview video' icon on a grid cell to open the Preview screen.

        Returns True if the icon was found and tapped.
        """
        cells = self.get_video_cells()
        if cell_index >= len(cells):
            logger.warning(
                "open_video_preview: index %d out of range (found %d cells)",
                cell_index, len(cells),
            )
            return False

        cell = cells[cell_index]
        try:
            icon = cell.find_element(*LOCATORS["cell_preview_icon"])
            icon.click()
            self.pause(2)
            logger.info("Grid cell[%d]: tapped 'ic preview video' → preview opened", cell_index)
            return True
        except NoSuchElementException:
            logger.warning("Grid cell[%d]: 'ic preview video' not found", cell_index)
            return False

    # ── Preview carousel — assertions & actions ───────────────────────────────

    def is_preview_screen_visible(self, timeout: int = DEFAULT_WAIT) -> bool:
        """Return True when the Preview carousel screen is shown.

        Detection signal: the 'Select All' button inside the navigation bar.
        """
        by, loc = LOCATORS["preview_screen_signal"]
        visible = self.is_visible(by, loc, timeout=timeout)
        logger.info("Preview carousel screen visible: %s", visible)
        return visible

    def is_preview_card_selected(self) -> bool | None:
        """Return the selection state of the checkbox in the first preview card.

        Uses ``get_attribute("selected")`` since the button name is always
        ``'ic unselected'`` regardless of visual state.

        Returns:
          ``True``  — the checkbox is in selected state (selected='true')
          ``False`` — the checkbox is in unselected state (selected='false')
          ``None``  — the checkbox element was not found
        """
        by, loc = LOCATORS["preview_card_checkbox"]
        try:
            checkbox = self.driver.find_element(by, loc)
            selected_attr = checkbox.get_attribute("selected")
            logger.info("Preview card[0] checkbox selected: %r", selected_attr)
            return selected_attr == "true"
        except NoSuchElementException:
            logger.warning("Preview card checkbox not found (locator: %s %r)", by, loc)
            return None

    def tap_preview_card_checkbox(self) -> bool:
        """Tap the checkbox in the first visible preview carousel card.

        Toggles the checkbox selection state.
        Returns True if the checkbox was found and tapped.
        """
        by, loc = LOCATORS["preview_card_checkbox"]
        try:
            self.tap(by, loc, timeout=DEFAULT_WAIT)
            self.pause(0.8)
            logger.info("Tapped preview card[0] checkbox")
            return True
        except TimeoutException:
            logger.warning("Preview card checkbox not tappable")
            return False

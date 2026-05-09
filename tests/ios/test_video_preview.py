"""
Test: TC-20260508-002 — Video Preview Carousel Checkbox Selection
Platform: iOS

Test Case Steps:
  1. Onboarding → home screen (Videos segment visible)
  2. Tap Videos segment on home screen
  3. Tap a non-empty video section (Screen Recordings)
  4. Select video[0] in the section grid by tapping its checkbox
  5. Verify video[0] is selected in the grid (selected attribute = 'true')
  6. Tap 'ic preview video' on video[0] → Preview carousel screen opens
  7. Verify Preview screen is visible (nav bar 'Select All' signal)

Expected Results:
  ER-2  A video selected in the section grid is pre-selected (checkbox selected='true')
        in the Preview carousel when that video's preview is opened.
  ER-1  The checkbox in the preview carousel can be toggled:
        tapping it when selected changes it to unselected (selected='false').

Implementation note on checkbox state detection:
  The app's checkbox button name is ALWAYS 'ic unselected' in both visual states.
  Selected vs unselected is detected via get_attribute("selected") == 'true'/'false'.
  Verified 2026-05-08 via diagnostic exploration test.
"""
import pytest

from pages.ios.home_page import LOCATORS as HOME_LOCATORS, HomePage
from pages.ios.onboarding_page import OnboardingPage
from pages.ios.video_page import VideoPage


@pytest.mark.regression
@pytest.mark.ios
def test_tc_20260508_002_video_preview_carousel_checkbox(driver):
    """TC-20260508-002: Grid checkbox selection persists in Preview; carousel checkbox toggles."""

    # ── Step 1: Navigate to home screen ──────────────────────────────────────
    onboarding = OnboardingPage(driver)
    onboarding.advance_to_home()

    home = HomePage(driver)
    home.dismiss_any_system_alert(timeout=5)

    # A full-screen analysis overlay or second paywall may cover the Tab Bar on
    # real devices where photos are already in the library.  Dismiss it if present.
    if not onboarding.is_visible(*HOME_LOCATORS["tab_bar"], timeout=10):
        home.dismiss_fullscreen_and_return_home(timeout=20)
        home.dismiss_any_system_alert(timeout=5)

    assert onboarding.is_visible(*HOME_LOCATORS["tab_bar"], timeout=20), (
        "Home Tab Bar not visible after onboarding. "
        "Possible causes: paywall not closed, GDPR dialog stuck, analysis overlay."
    )

    # ── Step 2: Tap Videos segment ───────────────────────────────────────────
    home.tap_photo_segment("Videos")

    # ── Step 3: Enter Screen Recordings section ───────────────────────────────
    video = VideoPage(driver)
    entered = video.tap_section("section_screen_recordings")
    assert entered, (
        "Could not enter 'Screen Recordings' section — section may be empty "
        "or the locator needs updating."
    )

    # Dismiss any system alert that may appear on entering the section.
    home.dismiss_any_system_alert(timeout=3)

    # ── Step 4: Select video[0] via grid checkbox ─────────────────────────────
    selected = video.select_video_in_grid(cell_index=0)
    assert selected, (
        "Could not tap the checkbox on video[0] in the section grid. "
        "The cell may have no 'ic unselected' button or the locator changed."
    )

    # ── Step 5: Verify video[0] is selected in grid ───────────────────────────
    # The button name stays 'ic unselected' in both states; use selected attribute.
    assert video.is_video_selected_in_grid(cell_index=0), (
        "video[0] checkbox does not show selected=true after tapping. "
        "Selection state did not change."
    )

    # ── Step 6: Open Preview carousel via 'ic preview video' ──────────────────
    opened = video.open_video_preview(cell_index=0)
    assert opened, (
        "Could not tap 'ic preview video' on video[0]. "
        "The top-left arrow icon was not found in the cell."
    )

    # ── Step 7: Verify Preview screen is visible ──────────────────────────────
    assert video.is_preview_screen_visible(timeout=10), (
        "Preview carousel screen not visible after tapping 'ic preview video'. "
        "Expected nav bar 'Select All' button — locator may need update."
    )

    # ── ER-2: Pre-selected video shows selected state in Preview ──────────────
    preview_selected = video.is_preview_card_selected()
    assert preview_selected is not None, (
        "Checkbox button not found in the first Preview carousel card. "
        "Check that (//XCUIElementTypeCollectionView)[1]//XCUIElementTypeCell[1] "
        "is correct for the current app build."
    )
    assert preview_selected is True, (
        "ER-2 FAILED: expected checkbox selected=true in preview for the pre-selected "
        "video, got selected=false. "
        "Videos selected in the grid are NOT pre-selected in the Preview carousel."
    )

    # ── ER-1: Checkbox in Preview carousel can be toggled ─────────────────────
    toggled = video.tap_preview_card_checkbox()
    assert toggled, (
        "Could not tap the Preview carousel checkbox. "
        "The checkbox may have moved or the locator is stale."
    )

    preview_selected_after = video.is_preview_card_selected()
    assert preview_selected_after is False, (
        f"ER-1 FAILED: expected checkbox selected=false after tapping (was selected=true), "
        f"got selected={preview_selected_after!r}. "
        "Checkbox toggle in the Preview carousel did not work."
    )

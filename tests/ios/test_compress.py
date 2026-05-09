"""
Test: TC-COMPRESS-001 — Photo Compress Entry to Quality Selector
Platform: iOS
"""
import pytest

from pages.ios.compress_page import LOCATORS as COMPRESS_LOCATORS, CompressPage
from pages.ios.home_page import LOCATORS as HOME_LOCATORS, HomePage
from pages.ios.onboarding_page import OnboardingPage


@pytest.mark.regression
@pytest.mark.ios
def test_tc_compress_001_photo_compress_quality_selector(driver):
    """TC-COMPRESS-001: Onboarding → Compress tab → Photos card → select photos
    → tap compress → verify Quality Selector screen is shown."""

    # ── Unit 1+2: Complete onboarding and reach home screen ──────────────────
    onboarding = OnboardingPage(driver)
    onboarding.advance_to_home()

    # Drain any lingering native alerts (photo permission / GDPR) that may
    # appear immediately after the paywall closes and before Tab Bar is visible.
    home = HomePage(driver)
    home.dismiss_any_system_alert(timeout=5)

    assert onboarding.is_visible(*HOME_LOCATORS["tab_bar"], timeout=20), (
        "Home Tab Bar not visible after onboarding. "
        "Possible causes: paywall not closed, GDPR dialog stuck."
    )
    home.tap_tab("tab_compress")

    # Photos permission alert may appear when entering Compress for the first time.
    # dismiss_any_system_alert() tries the most-permissive button first ("Allow Access
    # to All Photos") and returns False silently if no alert appears (already granted).
    home.dismiss_any_system_alert(timeout=5)

    # ── Unit 4: Tap the Photos compress card ─────────────────────────────────
    compress = CompressPage(driver)
    compress.tap_photos_card()

    # Handle any secondary permission alert that may appear after entering Photos
    home.dismiss_any_system_alert(timeout=3)

    # ── Unit 5: Select 2 photos from the photo grid ──────────────────────────
    compress.select_photos(count=2)

    # ── Unit 6: Tap the compress action button ───────────────────────────────
    compress.tap_compress_button()

    # ── Unit 7: Verify Quality Selector screen ───────────────────────────────
    assert compress.is_quality_selector_visible(timeout=15), (
        "Quality Selector screen not visible after tapping compress. "
        "Possible causes: compress button label changed, photo selection not confirmed, "
        "or Quality Selector locator needs update (⚠️ unverified at design time)."
    )

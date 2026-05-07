"""
test_smoke.py  (Android)
========================
Smoke Test – Complete App First-Launch Flow (Android)

Flow
----
  App Launch
     ↓  conftest clears app data via adb → fresh onboarding state
  Onboarding Screen 1  ("AI Smart Cleaning")
     ↓  tap Continue × N  (GDPR dialogs handled automatically)
  Paywall Screen
     ↓  tap Close (X button or top-right fallback)
  Notification Permission Dialog
     ↓  tap Don't allow
  Home Screen
     ↓  tap Smart Clean Now (main CTA)
     ↓  tap Photos → grant permission → back
     ↓  tap Contacts → grant permission → back
     ↓  tap Events → grant permission → back
     ↓  tap Compress → grant permission → back
     ↓  tap Videos → grant permission → back
     ↓  tap Secret Space → back
  PASS

HOW TO RUN
----------
  # Make sure an Android device / emulator is connected:
  adb devices

  # Run:
  python3 -m pytest tests/android/test_smoke.py -v

LOCATOR MAINTENANCE
-------------------
  If locators break after an app update, dump the page source:
    adb shell uiautomator dump /sdcard/ui.xml
    adb pull /sdcard/ui.xml
  Or use Appium Inspector connected to the active session.
  Update LOCATORS in pages/android/onboarding_page.py or
  pages/android/home_page.py accordingly.
"""
import logging

import pytest

from pages.android.onboarding_page import LOCATORS as ONBOARDING_LOCATORS, OnboardingPage
from pages.android.home_page import HomePage

logger = logging.getLogger(__name__)


@pytest.mark.smoke
@pytest.mark.android
def test_smoke_full_first_launch_flow(driver):
    """
    GIVEN  the app is launched fresh (adb pm clear in conftest resets app data)
    WHEN   the user taps Continue through all onboarding screens
     AND   closes the paywall
     AND   taps every home screen section (granting permissions as needed)
    THEN   the app navigates correctly without crashing
    """
    onboarding = OnboardingPage(driver)
    home = HomePage(driver)

    # ── Step 1: Onboarding should be visible ──────────────────────────────────
    assert onboarding.is_onboarding_visible(), (
        "Onboarding screen not visible after app launch.\n"
        "• Confirm adb pm clear succeeded (check conftest log).\n"
        "• Update LOCATORS['btn_continue'] / 'txt_first_screen' if the app UI changed."
    )
    logger.info("PASS onboarding visible")

    # ── Step 2: Tap Continue through all onboarding screens ───────────────────
    onboarding.advance_through_onboarding()
    logger.info("PASS tapped through all onboarding screens")

    # ── Step 3: Paywall should appear after the last screen ───────────────────
    # Dismiss any runtime permission dialogs that might have appeared during paywall load
    onboarding._dismiss_runtime_permissions()
    assert onboarding.is_paywall_visible(), (
        "Paywall not visible after completing onboarding.\n"
        "• Check LOCATORS['lbl_paywall'] in pages/android/onboarding_page.py.\n"
        "• The paywall copy may have changed – inspect with Appium Inspector."
    )
    logger.info("PASS paywall visible")

    # ── Step 4: Close the paywall ─────────────────────────────────────────────
    onboarding.close_paywall()
    logger.info("PASS paywall closed")

    # ── Step 5: Home screen should now be visible ─────────────────────────────
    assert home.is_home_visible(timeout=15), (
        "Home screen not visible after closing paywall.\n"
        "• Check LOCATORS['btn_smart_clean'] in pages/android/home_page.py.\n"
        "• GDPR may have re-appeared – increase rounds in close_paywall()."
    )
    logger.info("PASS home screen visible")

    # ── Step 6: Recover from network error if present ─────────────────────────
    home.recover_from_network_error()

    # ── Step 7: Tap Smart Clean Now (main CTA) ────────────────────────────────
    home.tap_smart_clean_now()
    logger.info("PASS Smart Clean Now tapped")

    # Return to home if the scan navigated away
    home.go_back_to_home()

    # ── Step 7: Tap every section card (grant permissions, then back) ─────────
    home.tap_all_sections()
    logger.info("PASS all home screen sections visited")

    # ── Final: recover from any lingering network error, then confirm home ─────
    home.recover_from_network_error()
    home.go_back_to_home()          # in case any section left a stray screen

    assert home.is_home_visible(timeout=10), (
        "Home screen not visible after visiting all sections.\n"
        "• A section may have navigated away without returning home."
    )
    logger.info("PASS Android smoke test complete — home screen confirmed")
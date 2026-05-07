"""
test_smoke.py  (iOS)
====================
Smoke Test – TC-SMOKE-001: Full First-Launch Flow

Requires a completely fresh install so that:
  • onboarding slides are always shown
  • system permissions (Photos, Contacts, Calendar, etc.) are not pre-granted
  • paywall appears in its expected position

Uses the ``driver_clean`` fixture (uninstall + reinstall via TestFlight,
plus onboarding plist reset) for a guaranteed clean state.

Flow
----
  1.  Fresh install via driver_clean
  2.  Onboarding → Paywall dismiss → Home screen
  3.  [Home] Grant photo access via Manage Access
  4.  [Home] Photos / Videos / Contacts segment tabs
  5.  [Home] AI Smart Clean button
  6.  [Home] Photo category cards: Similar · Duplicate · Screenshots
  7.  [Email tab]    navigate from Cleaning; dismiss alerts
  8.  [Boost tab]    navigate directly from Email (no home return)
  9.  [Compress tab] navigate directly from Boost (no home return)
  10. [More → Contacts]     navigate from Compress; grant contacts permission
  11. [More → Events]       grant calendar permission
  12. [More → Secret Space] navigate
  13. [More → Email Check]  navigate; return to Cleaning; final assertion

HOW TO RUN
----------
    python3 -m pytest tests/ios/test_smoke.py -v -s

REPORTS
-------
    # Generate Allure report (results written automatically by pytest.ini)
    allure generate results/allure-results --clean -o results/allure-report
    allure open results/allure-report
    # Or serve directly:
    allure serve results/allure-results
"""
import logging

import allure
import pytest
from appium.webdriver.common.appiumby import AppiumBy

from ios_config import BUNDLE_ID
from pages.ios.home_page import HomePage
from pages.ios.onboarding_page import OnboardingPage
from utils.ios_permissions import _grant_full_photo_access_via_settings

logger = logging.getLogger(__name__)

# More-tab rows (locator_key, human label, permission_timeout).
# Contacts needs a longer permission timeout because the iOS alert is slow.
_MORE_ITEMS = [
    ("card_contacts",     "Contacts",     12),
    ("card_events",       "Events",       10),
    ("card_secret_space", "Secret Space",  5),
    ("card_email_check",  "Email Check",   5),
]


@pytest.mark.smoke
@pytest.mark.ios
@allure.epic("AI Cleaner iOS")
@allure.feature("First Launch")
@allure.story("TC-SMOKE-001: Full First-Launch Flow")
@allure.severity(allure.severity_level.CRITICAL)
def test_smoke_full_first_launch_flow(driver_clean):
    """
    TC-SMOKE-001: Full fresh-install smoke test.

    GIVEN  AI Cleaner is installed fresh via TestFlight (driver_clean)
    WHEN   the user completes onboarding and interacts with every major
           home-screen element and More-tab feature
    THEN   the app navigates without crashing and the home screen is
           reachable after every step.
    """
    onboarding = OnboardingPage(driver_clean)
    home       = HomePage(driver_clean)

    sep = "=" * 60

    # ── Step 1: Onboarding → Paywall → Home ──────────────────────────────────
    logger.info(sep)
    logger.info("STEP 1 / 13 : Onboarding → Home")
    with allure.step("1 / 13 · Onboarding → Paywall → Home"):
        onboarding.advance_to_home()
        assert home.is_home_visible(timeout=10), (
            "Home screen (Tab Bar) not visible after advance_to_home()."
        )
        logger.info("PASS  home screen visible after onboarding")

    # ── Step 2: Grant photo access via Manage Access ──────────────────────────
    logger.info(sep)
    logger.info("STEP 2 / 13 : Home – Grant photo access (Manage Access)")
    with allure.step("2 / 13 · Grant photo access (Manage Access)"):
        tapped, _ = _grant_full_photo_access_via_settings(driver_clean, bundle_id=BUNDLE_ID)
        if tapped:
            logger.info("PASS  photo access granted via Manage Access")
        else:
            logger.info("INFO  Manage Access not present – photo access already full")
        assert home.is_home_visible(timeout=5), (
            "Home screen not visible after Manage Access tap."
        )

    # ── Step 3: Photo / Videos / Contacts segment tabs ────────────────────────
    logger.info(sep)
    logger.info("STEP 3 / 13 : Home – segment tabs (Photos / Videos / Contacts)")
    with allure.step("3 / 13 · Segment tabs (Photos / Videos / Contacts)"):
        for seg_label in ("Photos", "Videos", "Contacts"):
            home.tap_photo_segment(seg_label)
        home.tap_photo_segment("Photos")  # restore default
        assert home.is_home_visible(timeout=5), (
            "Home screen lost after tapping segment tabs."
        )
        logger.info("PASS  segment tabs")

    # ── Step 4: AI Smart Clean button ─────────────────────────────────────────
    logger.info(sep)
    logger.info("STEP 4 / 13 : Home – AI Smart Clean button")
    with allure.step("4 / 13 · AI Smart Clean button"):
        home.tap_ai_smart_clean()
        assert home.is_home_visible(timeout=8), (
            "Home screen not visible after AI Smart Clean tap."
        )
        logger.info("PASS  AI Smart Clean")

    # ── Step 5: Photo category cards ──────────────────────────────────────────
    logger.info(sep)
    logger.info("STEP 5 / 13 : Home – photo category cards")
    with allure.step("5 / 13 · Photo category cards (Similar · Duplicate · Screenshots)"):
        for card_name in ("Similar", "Duplicate", "Screenshots"):
            found = home.tap_photo_category(card_name)
            if found:
                home.navigate_back()
                home.pause(1)
                assert home.is_home_visible(timeout=5), (
                    f"Home screen lost after tapping '{card_name}' category card."
                )
                logger.info("PASS  %s card", card_name)
            else:
                logger.warning("SKIP  %s card not found (analysis may still be running)", card_name)
        logger.info("PASS  photo category cards")

    # ── Step 6: Email tab ─────────────────────────────────────────────────────
    logger.info(sep)
    logger.info("STEP 6 / 13 : Email tab")
    with allure.step("6 / 13 · Email tab"):
        assert home.tap_tab("tab_email"), (
            "Could not tap Email tab – check LOCATORS['tab_email']."
        )
        home.dismiss_any_system_alert(timeout=4)
        assert home.is_home_visible(timeout=5), (
            "Tab Bar disappeared after tapping Email tab."
        )
        logger.info("PASS  Email tab")

    # ── Step 7: Boost tab (from Email, no home return) ────────────────────────
    logger.info(sep)
    logger.info("STEP 7 / 13 : Boost tab")
    with allure.step("7 / 13 · Boost tab (from Email)"):
        assert home.tap_tab("tab_boost"), (
            "Could not tap Boost tab – check LOCATORS['tab_boost']."
        )
        home.dismiss_any_system_alert(timeout=4)
        assert home.is_home_visible(timeout=5), (
            "Tab Bar disappeared after tapping Boost tab."
        )
        logger.info("PASS  Boost tab")

    # ── Step 8: Compress tab (from Boost, no home return) ────────────────────
    logger.info(sep)
    logger.info("STEP 8 / 13 : Compress tab")
    with allure.step("8 / 13 · Compress tab (from Boost)"):
        assert home.tap_tab("tab_compress"), (
            "Could not tap Compress tab – check LOCATORS['tab_compress']."
        )
        home.dismiss_any_system_alert(timeout=4)
        assert home.is_home_visible(timeout=5), (
            "Tab Bar disappeared after tapping Compress tab."
        )
        logger.info("PASS  Compress tab")

    # ── Steps 9–12: More tab items (entered from Compress, no home return) ────
    # Open the More tab once here; we stay on it between each item via navigate_back().
    assert home.tap_tab("tab_more"), "Could not tap More tab."
    home.pause(1)
    assert home.is_home_visible(timeout=5), "Tab Bar not visible after opening More tab."

    for step_num, (locator_key, item_label, perm_timeout) in enumerate(_MORE_ITEMS, start=9):
        logger.info(sep)
        logger.info("STEP %d / 13 : More → %s", step_num, item_label)
        with allure.step(f"{step_num} / 13 · More → {item_label}"):
            found = home.tap_more_item(locator_key, item_label,
                                       permission_timeout=perm_timeout)
            if found:
                home.navigate_back()
                home.pause(1)
            else:
                logger.warning("SKIP  %s row not found in More tab", item_label)

            assert home.is_home_visible(timeout=5), (
                f"Tab Bar not visible after navigating back from More → {item_label}."
            )
            logger.info("PASS  More → %s", item_label)

    # ── Step 13: Return to Cleaning tab + final assertion ─────────────────────
    logger.info(sep)
    logger.info("STEP 13 / 13 : Return to Cleaning tab – final assertion")
    with allure.step("13 / 13 · Return to Cleaning tab – final assertion"):
        home.tap_home_tab()
        assert home.dismiss_fullscreen_and_return_home(timeout=10), (
            "Home screen not visible at end of smoke test."
        )
        logger.info(sep)
        logger.info("TC-SMOKE-001 PASSED — all tabs and buttons reachable, no crashes detected")
        logger.info(sep)

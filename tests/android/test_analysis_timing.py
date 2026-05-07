"""
test_analysis_timing.py
-----------------------
Measure how long the AI Cleaner app takes to complete its initial analysis
after being granted media permissions for the first time.

Test flow
---------
1. Uninstall + reinstall the APK  (clears all runtime permissions)
2. Upload test photos (859 images) + test videos (20 clips) to the device
3. Start an Appium session (NO permission pre-grants)
4. Navigate through onboarding + paywall → home screen
5. Grant media permissions via adb (MANAGE_EXTERNAL_STORAGE + READ_MEDIA_VISUAL_USER_SELECTED)
6. Restart the app (terminate → activate)
7. Record when the "Analyzing files on your device..." banner appears
8. Wait until the banner disappears
9. Assert + report the total analysis duration

Why this test exists
--------------------
The analysis duration is a key performance indicator for the app.  A regression
(banner taking much longer to disappear) would indicate a slow-down in the
background scan pipeline.
"""
import logging
import os
import subprocess
import time

import pytest
from appium import webdriver
from appium.options.android import UiAutomator2Options
from appium.webdriver.common.appiumby import AppiumBy

from android_config import (
    APPIUM_URL,
    ANDROID_CAPABILITIES,
    ANDROID_DEVICE_UDID,
    ANDROID_APP_PACKAGE,
    LONG_WAIT,
)
from pages.android.onboarding_page import OnboardingPage
from pages.android.home_page import HomePage
from utils.photo_upload import (
    generate_test_videos,
    upload_photos_to_android,
    upload_videos_to_android,
)

logger = logging.getLogger(__name__)

# ── Constants ──────────────────────────────────────────────────────────────────
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
APK_PATH = os.path.join(_ROOT, "build", "android", "ai-cleaner-1.apk")

# Text of the banner that appears while the app is scanning the media library
ANALYSIS_BANNER = "Analyzing files on your device..."
BANNER_LOCATOR  = (
    AppiumBy.ANDROID_UIAUTOMATOR,
    f'new UiSelector().text("{ANALYSIS_BANNER}")',
)

# Maximum time (seconds) we are willing to wait for analysis to complete.
# Fail the test if the banner is still visible after this deadline.
ANALYSIS_TIMEOUT = 300


# ── Fixture ────────────────────────────────────────────────────────────────────

@pytest.fixture(scope="function")
def driver_analysis():
    """
    Function-scoped Appium driver fixture for the analysis timing test.

    Unlike the smoke-test fixture, this one:
    - Does a FULL reinstall (adb uninstall + adb install) so permissions reset
    - Does NOT pre-grant media permissions before onboarding
    - Grants permissions AFTER reaching the home screen, then restarts the app
      so the analysis pipeline is triggered from a clean state
    """
    # ── 1. Reinstall ──────────────────────────────────────────────────────────
    logger.info("Reinstalling %s on %s …", ANDROID_APP_PACKAGE, ANDROID_DEVICE_UDID)
    subprocess.run(
        ["adb", "-s", ANDROID_DEVICE_UDID, "uninstall", ANDROID_APP_PACKAGE],
        capture_output=True,
    )
    result = subprocess.run(
        ["adb", "-s", ANDROID_DEVICE_UDID, "install", APK_PATH],
        capture_output=True, text=True,
    )
    assert "Success" in result.stdout, (
        f"APK install failed.\n  stdout: {result.stdout}\n  stderr: {result.stderr}"
    )
    logger.info("App reinstalled successfully.")

    # Keep screen on while USB is connected (prevents mid-test disconnects)
    subprocess.run(
        ["adb", "-s", ANDROID_DEVICE_UDID, "shell", "svc", "power", "stayon", "usb"],
        capture_output=True,
    )

    # ── 2. Seed device media library ──────────────────────────────────────────
    logger.info("Generating test videos (skips already-generated files) …")
    generate_test_videos(count=20)

    logger.info("Uploading videos to device …")
    n_videos = upload_videos_to_android(device_serial=ANDROID_DEVICE_UDID)
    logger.info("Uploaded %d video(s).", n_videos)

    logger.info("Uploading photos to device …")
    n_photos = upload_photos_to_android(device_serial=ANDROID_DEVICE_UDID)
    logger.info("Uploaded %d photo(s).", n_photos)

    # ── 3. Start Appium session ───────────────────────────────────────────────
    options = UiAutomator2Options()
    options.load_capabilities(ANDROID_CAPABILITIES)
    driver = webdriver.Remote(APPIUM_URL, options=options)
    driver.implicitly_wait(0)
    logger.info("Appium session started – waiting 5 s for UI to stabilise …")
    time.sleep(5)

    # ── 4. Navigate onboarding → paywall → home ───────────────────────────────
    onboarding = OnboardingPage(driver)

    # Dismiss GDPR consent if it appears before onboarding
    onboarding.handle_consent_if_present(timeout=5)

    if onboarding.is_onboarding_visible(timeout=LONG_WAIT):
        logger.info("Onboarding detected – advancing …")
        onboarding.advance_through_onboarding()
    else:
        logger.warning("Onboarding not visible – skipping onboarding step")

    if onboarding.is_paywall_visible(timeout=LONG_WAIT):
        logger.info("Paywall detected – closing …")
        onboarding.close_paywall()
    else:
        logger.warning("Paywall not visible – may have been skipped")

    home = HomePage(driver)
    # With heavy media scanning in background, home may take up to 60s to appear
    assert home.is_home_visible(timeout=60), (
        "Home screen not visible after onboarding/paywall.\n"
        "Check that onboarding locators still match the installed APK."
    )
    logger.info("Reached home screen (permissions NOT yet granted).")

    # ── 5. Grant media permissions via adb ────────────────────────────────────
    for op in ("MANAGE_EXTERNAL_STORAGE", "READ_MEDIA_VISUAL_USER_SELECTED"):
        r = subprocess.run(
            ["adb", "-s", ANDROID_DEVICE_UDID, "shell",
             "appops", "set", ANDROID_APP_PACKAGE, op, "allow"],
            capture_output=True, text=True,
        )
        status = "OK" if r.returncode == 0 else f"FAILED – {r.stderr.strip()}"
        logger.info("appops set %s → %s", op, status)

    # ── 6. Restart the app to trigger fresh analysis ──────────────────────────
    logger.info("Terminating app …")
    driver.terminate_app(ANDROID_APP_PACKAGE)
    time.sleep(2)
    logger.info("Activating app …")
    driver.activate_app(ANDROID_APP_PACKAGE)
    # Give the app a few seconds to start before the test body takes over.
    time.sleep(5)

    yield driver

    # ── Teardown ──────────────────────────────────────────────────────────────
    try:
        driver.quit()
    except Exception as e:
        logger.warning("driver.quit() raised %s (ignored)", e)


# ── Test ───────────────────────────────────────────────────────────────────────

@pytest.mark.benchmark
@pytest.mark.android
def test_analysis_banner_timing(driver_analysis):
    """
    After a fresh install + media permission grant, verify that the
    'Analyzing files on your device...' banner eventually disappears
    and report how long the analysis took.

    Assertions
    ----------
    - Home screen is visible after app restart
    - Analysis banner disappears within ANALYSIS_TIMEOUT seconds
    """
    driver = driver_analysis
    home   = HomePage(driver)
    onboarding = OnboardingPage(driver)
    by, loc = BANNER_LOCATOR

    # ── Wait for home screen (dismiss any billing paywalls that re-appear) ────
    # After a cold restart the billing service may re-show the paywall once or
    # twice before settling.  Keep dismissing until the home screen is stable.
    logger.info("Waiting for home screen (dismissing paywalls if needed) …")
    _t0 = time.monotonic()
    _home_ok = False
    while time.monotonic() - _t0 < 120:
        if home.is_home_visible(timeout=5):
            _home_ok = True
            break
        if onboarding.is_paywall_visible(timeout=5):
            logger.info("Paywall re-appeared after restart – dismissing …")
            onboarding.close_paywall()
        else:
            logger.info("Neither home nor paywall visible – waiting 3 s …")
            time.sleep(3)

    assert _home_ok, (
        "Home screen not visible after app restart.\n"
        "The app may have crashed or shown an unexpected screen."
    )

    # ── Phase 1: detect the analysis banner ───────────────────────────────────
    logger.info("Checking for analysis banner: '%s' …", ANALYSIS_BANNER)
    banner_appeared = home.is_visible(by, loc, timeout=15)
    t_start = time.monotonic()

    if banner_appeared:
        logger.info("Analysis banner IS present – starting timer.")
    else:
        logger.info(
            "Analysis banner NOT detected within 15 s.\n"
            "  Possible reasons:\n"
            "    • Analysis completed very quickly (cached results)\n"
            "    • Banner appeared and disappeared before we checked\n"
            "  Timer starts now; we will still verify the banner is gone."
        )

    # ── Phase 2: wait for banner to disappear ─────────────────────────────────
    logger.info("Waiting up to %d s for analysis to complete …", ANALYSIS_TIMEOUT)
    banner_gone = False

    while time.monotonic() - t_start < ANALYSIS_TIMEOUT:
        if not home.is_visible(by, loc, timeout=2):
            banner_gone = True
            break
        elapsed = time.monotonic() - t_start
        logger.info("  … still analyzing (%.0f s elapsed)", elapsed)
        time.sleep(3)

    elapsed = time.monotonic() - t_start

    # ── Report ────────────────────────────────────────────────────────────────
    if banner_gone:
        logger.info("PASS  Analysis completed in %.1f s", elapsed)
        print(f"\n[analysis_timing] banner disappeared in {elapsed:.1f} s")
    else:
        logger.warning("TIMEOUT  Analysis still running after %.1f s", elapsed)

    assert banner_gone, (
        f"Analysis banner '{ANALYSIS_BANNER}' still visible after {elapsed:.0f} s.\n"
        f"  Device: {ANDROID_DEVICE_UDID}\n"
        f"  Media uploaded: photos=859, videos=20\n"
        "  The scan pipeline may be stuck or extremely slow."
    )

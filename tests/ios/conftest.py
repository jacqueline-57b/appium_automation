"""
conftest.py  (iOS)
==================
Session and function-scoped Appium driver fixtures for iOS tests.

Device-management helpers, TestFlight automation, and permission utilities
have been extracted to dedicated modules under utils/ to keep this file
focused solely on fixture definitions:

  utils/ios_device.py     – install, uninstall, query apps via xcrun devicectl
  utils/testflight.py     – install_from_testflight, overlay dismissal
  utils/ios_permissions.py – photo access via Settings automation
"""
import logging
import os
import plistlib
import subprocess
import tempfile
import time

import pytest
from appium import webdriver
from appium.options.ios import XCUITestOptions

from ios_config import (
    APPIUM_URL,
    BUNDLE_ID,
    DEVICE_UDID,
    IOS_CAPABILITIES,
    REINSTALL_APP_IPA,
    REINSTALL_FROM_TESTFLIGHT,
    REAL_DEVICE_CAPABILITIES,
    SIMULATOR_UDID,
    TESTFLIGHT_BUNDLE_ID,
    USE_REAL_DEVICE,
)
from utils.ios_device import (
    install_app_on_device,
    uninstall_app_from_device,
)
from utils.testflight import (
    _dismiss_system_alerts_and_wait,
    _wait_for_app_ready,
    install_from_testflight,
)
from utils.photo_upload import upload_photos_to_ios_simulator

logger = logging.getLogger(__name__)

# ── Failure screenshot hook ───────────────────────────────────────────────────

@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Save a screenshot to workflow/tmp/failures/ whenever a test call fails."""
    outcome = yield
    report = outcome.get_result()

    if report.when == "call" and report.failed:
        # Try both fixtures (session-scoped and function-scoped)
        drv = item.funcargs.get("driver_clean") or item.funcargs.get("driver")
        if drv is None:
            return

        screenshot_dir = os.path.join(
            os.path.dirname(__file__), "..", "..", "workflow", "tmp", "failures"
        )
        os.makedirs(screenshot_dir, exist_ok=True)
        ts = time.strftime("%Y%m%d_%H%M%S")
        name = f"{item.name}_{ts}.png"
        path = os.path.abspath(os.path.join(screenshot_dir, name))
        try:
            drv.save_screenshot(path)
            logger.info("Failure screenshot saved: %s", path)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not save failure screenshot: %s", exc)

# Keys to delete from UserDefaults to reset onboarding state.
#
# Verified via plist inspection after fresh TestFlight install (v5.6 build 1893):
#   • 'HasBeenInitialized'      – 'true' once the app has completed first-launch init
#   • 'firstLaunchTime'         – millisecond timestamp of first launch
#   • 'onboardingShowSlides'    – True when slides have already been shown
#   • 'onboardingShowPricing'   – True when paywall has already been shown
#   • 'onboarding_slides_layout'– A/B variant string; clearing forces re-fetch
#   • 'IS_GET_STARTED'          – legacy guard key (older builds)
_ONBOARDING_RESET_KEYS = [
    "HasBeenInitialized",
    "firstLaunchTime",
    "IS_GET_STARTED",
    "onboardingShowSlides",
    "onboardingShowPricing",
    "onboarding_slides_layout",
]

# Set to False to skip photo upload (speeds up runs when photos already seeded)
UPLOAD_PHOTOS = True


# ── Private helpers ───────────────────────────────────────────────────────────

def _do_testflight_reinstall(label: str) -> None:
    """Uninstall the app and reinstall via TestFlight UI automation.

    Calls ``pytest.fail`` immediately if the install cannot be confirmed so
    that the fixture teardown happens cleanly rather than silently proceeding
    with a broken state.
    """
    logger.info("[%s] Uninstalling + reinstalling via TestFlight…", label)
    uninstall_app_from_device(BUNDLE_ID, DEVICE_UDID)
    success = install_from_testflight(
        app_name="AI Cleaner",
        appium_url=APPIUM_URL,
        real_device_caps=REAL_DEVICE_CAPABILITIES,
        testflight_bundle_id=TESTFLIGHT_BUNDLE_ID,
        bundle_id=BUNDLE_ID,
        device_udid=DEVICE_UDID,
    )
    if not success:
        pytest.fail(
            f"[{label}] TestFlight install failed. Check logs for details."
        )
    logger.info("[%s] TestFlight reinstall complete – all permissions cleared", label)


def _do_ipa_reinstall(label: str) -> None:
    """Uninstall the app and reinstall from a local IPA (~10–20 s)."""
    logger.info("[%s] Reinstalling from local IPA: %s", label, REINSTALL_APP_IPA)
    uninstall_app_from_device(BUNDLE_ID, DEVICE_UDID)
    install_app_on_device(REINSTALL_APP_IPA, DEVICE_UDID)
    logger.info("[%s] IPA reinstall complete – all permissions cleared", label)


def reset_onboarding_state_real_device(driver) -> None:
    """Reset the app's onboarding state on a real device.

    Steps:
      1. Terminate the app so the plist is flushed to disk.
      2. Download the UserDefaults plist via xcrun devicectl.
      3. Delete all onboarding-related keys (see _ONBOARDING_RESET_KEYS).
      4. Upload the modified plist back.
      5. Relaunch the app.

    This is needed because ``mobile: clearApp`` is simulator-only, and iOS
    preserves the app data container across uninstall/reinstall cycles.
    """
    logger.info("Real device: resetting onboarding state via UserDefaults plist…")

    # 1. Terminate app so plist is flushed to disk
    try:
        driver.terminate_app(BUNDLE_ID)
        time.sleep(1)
    except Exception:
        pass

    with tempfile.TemporaryDirectory() as tmpdir:
        plist_path = os.path.join(tmpdir, f"{BUNDLE_ID}.plist")

        # 2. Download plist from device
        result = subprocess.run(
            [
                "xcrun", "devicectl", "device", "copy", "from",
                "--device", DEVICE_UDID,
                "--domain-type", "appDataContainer",
                "--domain-identifier", BUNDLE_ID,
                "--source", f"Library/Preferences/{BUNDLE_ID}.plist",
                "--destination", plist_path,
            ],
            capture_output=True, text=True
        )
        if result.returncode != 0:
            logger.warning("Could not download plist: %s", result.stderr)
            driver.activate_app(BUNDLE_ID)
            time.sleep(1)
            return

        # 3. Remove onboarding keys and force single-slide layout
        with open(plist_path, "rb") as f:
            data = plistlib.load(f)

        onboard_keys = {k: v for k, v in data.items() if "onboard" in k.lower()}
        if onboard_keys:
            logger.info("Current onboarding-related plist keys: %s", onboard_keys)

        removed = [k for k in _ONBOARDING_RESET_KEYS if k in data]
        for key in _ONBOARDING_RESET_KEYS:
            data.pop(key, None)

        # Force single-slide onboarding so the test always sees exactly one slide.
        data["marketing_onboarding_slides_layout"] = "0"
        logger.info(
            "Set marketing_onboarding_slides_layout='0' (1-slide mode). "
            "Removed keys: %s", removed
        )

        with open(plist_path, "wb") as f:
            plistlib.dump(data, f)

        # 4. Upload modified plist back to device
        upload = subprocess.run(
            [
                "xcrun", "devicectl", "device", "copy", "to",
                "--device", DEVICE_UDID,
                "--domain-type", "appDataContainer",
                "--domain-identifier", BUNDLE_ID,
                "--source", plist_path,
                "--destination", f"Library/Preferences/{BUNDLE_ID}.plist",
            ],
            capture_output=True, text=True
        )
        if upload.returncode != 0:
            logger.warning("Could not upload plist: %s", upload.stderr)
        else:
            logger.info("Onboarding reset complete – plist uploaded successfully")

    # 5. Relaunch app
    driver.activate_app(BUNDLE_ID)
    time.sleep(1)


def _create_appium_session() -> webdriver.Remote:
    """Create a new Appium session for AI Cleaner and disable implicit waits."""
    options = XCUITestOptions()
    options.load_capabilities(IOS_CAPABILITIES)
    driver = webdriver.Remote(APPIUM_URL, options=options)
    driver.implicitly_wait(0)
    return driver


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def driver():
    """Session-scoped Appium driver.

    Optionally reinstalls AI Cleaner before creating the session:

    * ``REINSTALL_FROM_TESTFLIGHT=true`` – uninstall + reinstall via TestFlight
    * ``REINSTALL_APP_IPA`` set          – uninstall + reinstall from a local IPA

    Both flags are ignored when ``USE_REAL_DEVICE=False`` (simulator uses
    Appium's ``fullReset`` capability instead).
    """
    # ── Seed the simulator photo library ──────────────────────────────────────
    if UPLOAD_PHOTOS and not USE_REAL_DEVICE:
        logger.info("Uploading test photos to iOS Simulator (%s)…", SIMULATOR_UDID)
        count = upload_photos_to_ios_simulator(udid=SIMULATOR_UDID)
        logger.info("Photo upload complete – %d image(s) submitted to simulator", count)
    elif UPLOAD_PHOTOS and USE_REAL_DEVICE:
        logger.info("Photo upload skipped for real device – use iTunes / iCloud to pre-seed photos.")

    # ── Optional reinstall ────────────────────────────────────────────────────
    if USE_REAL_DEVICE:
        if REINSTALL_APP_IPA:
            _do_ipa_reinstall("driver")
        elif REINSTALL_FROM_TESTFLIGHT:
            _do_testflight_reinstall("driver")
    elif REINSTALL_FROM_TESTFLIGHT or REINSTALL_APP_IPA:
        logger.warning(
            "Reinstall flag set but USE_REAL_DEVICE=False – "
            "skipping (simulator uses Appium fullReset)"
        )

    # ── Create session ────────────────────────────────────────────────────────
    _driver = _create_appium_session()

    if USE_REAL_DEVICE:
        reset_onboarding_state_real_device(_driver)

    logger.info("App launched – waiting for UI to stabilise…")
    _wait_for_app_ready(_driver)

    yield _driver

    _driver.quit()


@pytest.fixture(scope="function")
def driver_clean():
    """Function-scoped driver that always reinstalls the app before every test.

    A full reinstall resets all iOS system permissions (Photos, Calendar,
    Contacts, etc.), giving each test a clean slate.

    Reinstall method (checked in priority order):
      1. ``REINSTALL_APP_IPA`` set  – fast local IPA via xcrun devicectl (~10–20 s)
      2. ``USE_REAL_DEVICE=True``   – TestFlight UI automation (~2–5 min)
      3. ``USE_REAL_DEVICE=False``  – simulator fullReset handled by Appium caps
    """
    # ── Step 1: Reinstall ─────────────────────────────────────────────────────
    if USE_REAL_DEVICE:
        if REINSTALL_APP_IPA:
            _do_ipa_reinstall("driver_clean")
        else:
            _do_testflight_reinstall("driver_clean")
    else:
        logger.info("[driver_clean] Simulator detected – relying on Appium fullReset")

    # ── Step 2: Create Appium session ─────────────────────────────────────────
    _driver = _create_appium_session()

    # ── Step 3: Reset onboarding plist + force 1-slide mode ──────────────────
    if USE_REAL_DEVICE:
        reset_onboarding_state_real_device(_driver)

    # ── Step 4: Dismiss system alerts and wait for app UI ────────────────────
    _dismiss_system_alerts_and_wait(_driver, timeout=30)

    yield _driver

    _driver.quit()

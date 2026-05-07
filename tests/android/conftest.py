"""
conftest.py  (Android)
======================
Session-scoped Appium driver fixture for Android tests.

Setup sequence
--------------
1. Clear app data via  adb shell pm clear  (ensures fresh onboarding state)
2. Push test photos to the emulator and trigger media scan
3. Create Appium / UiAutomator2 session
4. Wait for the app UI to stabilise
5. Yield the driver to all tests in this session
6. Quit the session
"""
import time
import logging

import pytest
from appium import webdriver
from appium.options.android import UiAutomator2Options

from android_config import (
    APPIUM_URL,
    ANDROID_CAPABILITIES,
    ANDROID_DEVICE_UDID,
    ANDROID_APP_PACKAGE,
    clear_app_data,
)
from utils.photo_upload import upload_photos_to_android

logger = logging.getLogger(__name__)

# Set to False to skip photo upload when photos are already on the device
UPLOAD_PHOTOS = True

# Permissions to pre-grant via adb after clearing app data.
# pm grant handles standard dangerous permissions (Contacts, Calendar).
# appops handles special permissions (All Files Access, Visual Media).
_PM_PERMISSIONS_TO_GRANT = [
    "android.permission.READ_CONTACTS",   # Contacts
    "android.permission.READ_CALENDAR",   # Events
    "android.permission.WRITE_CALENDAR",  # Events (write)
]

# appops permissions – covers Photos, Videos, Compress on Android 13/14.
# These cannot be granted via pm grant; they require either UI interaction
# or the appops override used here.
_APPOPS_TO_ALLOW = [
    "MANAGE_EXTERNAL_STORAGE",           # All Files Access (Photos / Videos / Compress)
    "READ_MEDIA_VISUAL_USER_SELECTED",   # Android 14 partial media access
]


def _grant_app_permissions(device_serial: str, package: str):
    """
    Pre-grant required permissions via adb after pm clear.

    Uses pm grant for standard dangerous permissions and appops set for
    special permissions (All Files Access / media access) that cannot be
    granted via pm grant.

    This prevents system dialogs from blocking the test flow while still
    ensuring the app has the access it needs for every section.
    """
    import subprocess

    # ── Standard dangerous permissions via pm grant ────────────────────────────
    for perm in _PM_PERMISSIONS_TO_GRANT:
        result = subprocess.run(
            ["adb", "-s", device_serial, "shell", "pm", "grant", package, perm],
            capture_output=True, text=True,
        )
        if result.returncode == 0:
            logger.info("pm grant OK: %s", perm)
        else:
            logger.warning("pm grant FAILED for %s: %s", perm,
                           (result.stderr or result.stdout).strip())

    # ── Special permissions via appops set ─────────────────────────────────────
    for op in _APPOPS_TO_ALLOW:
        result = subprocess.run(
            ["adb", "-s", device_serial, "shell", "appops", "set", package, op, "allow"],
            capture_output=True, text=True,
        )
        if result.returncode == 0:
            logger.info("appops allow OK: %s", op)
        else:
            logger.warning("appops allow FAILED for %s: %s", op,
                           (result.stderr or result.stdout).strip())


@pytest.fixture(scope="session")
def driver():
    """
    Session-scoped Appium driver for Android.

    - Clears app data before the session so onboarding always shows.
    - Pre-grants key runtime permissions (Photos, Contacts, Calendar) via adb
      so the test can navigate every section without system dialogs blocking it.
    - Uses UiAutomator2Options for type-safe capability loading.
    - Disables implicit wait in favour of explicit WebDriverWait everywhere.
    """
    # ── Reset app to fresh state ───────────────────────────────────────────────
    logger.info("Clearing Android app data via adb (device: %s, pkg: %s)…",
                ANDROID_DEVICE_UDID, ANDROID_APP_PACKAGE)
    ok, msg = clear_app_data()
    if ok:
        logger.info("App data cleared: %s", msg)
    else:
        logger.warning("adb pm clear failed (app may not be installed): %s", msg)

    # ── Keep screen on while USB is connected (prevents mid-test disconnects) ──
    import subprocess as _sp
    _sp.run(
        ["adb", "-s", ANDROID_DEVICE_UDID, "shell", "svc", "power", "stayon", "usb"],
        capture_output=True,
    )
    logger.info("Screen stay-on (USB) enabled on %s", ANDROID_DEVICE_UDID)

    # ── Pre-grant runtime permissions ─────────────────────────────────────────
    logger.info("Pre-granting runtime permissions for %s on %s…", ANDROID_APP_PACKAGE, ANDROID_DEVICE_UDID)
    _grant_app_permissions(ANDROID_DEVICE_UDID, ANDROID_APP_PACKAGE)
    logger.info("Runtime permissions granted.")

    # ── Seed device photo library ──────────────────────────────────────────────
    if UPLOAD_PHOTOS:
        logger.info("Pushing test photos to Android device (%s)…", ANDROID_DEVICE_UDID)
        count = upload_photos_to_android(device_serial=ANDROID_DEVICE_UDID)
        logger.info("Photo upload complete – %d image(s) pushed to device", count)

    # ── Start Appium session ───────────────────────────────────────────────────
    options = UiAutomator2Options()
    options.load_capabilities(ANDROID_CAPABILITIES)

    _driver = webdriver.Remote(APPIUM_URL, options=options)
    _driver.implicitly_wait(0)          # explicit waits only

    logger.info("Android app launched – waiting 5s for UI to stabilise…")
    time.sleep(5)

    # Dismiss any GDPR consent or runtime permission dialogs that appear at launch
    # before the test body sees the driver (so onboarding is always the first screen).
    _handle_launch_dialogs(_driver)

    yield _driver

    _driver.quit()


def _handle_launch_dialogs(driver, timeout=20):
    """
    After app launch, dismiss any dialogs (GDPR, notification permission, contacts, etc.)
    that appear before the onboarding screen is stable.

    Runs for up to *timeout* seconds, tapping known dialog buttons until quiet.
    """
    from appium.webdriver.common.appiumby import AppiumBy
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC

    DISMISS_CANDIDATES = [
        # GDPR consent
        (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("Consent")'),
        # Notification permission – DENY only (permissions are pre-granted via adb)
        (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("Don\u2019t allow")'),   # curly apostrophe
        (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("Don\'t allow")'),        # straight apostrophe
    ]

    import time as _time
    deadline = _time.time() + timeout
    while _time.time() < deadline:
        tapped = False
        for by, loc in DISMISS_CANDIDATES:
            try:
                el = WebDriverWait(driver, 1).until(
                    EC.element_to_be_clickable((by, loc))
                )
                el.click()
                logger.info("Launch dialog dismissed: %s", loc)
                _time.sleep(1)
                tapped = True
                break
            except Exception:
                pass
        if not tapped:
            break  # no dialogs found – stop polling
    logger.info("Launch dialog handling complete.")

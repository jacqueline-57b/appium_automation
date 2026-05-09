"""
ios_config.py
-------------
iOS device capabilities and app-level settings for the Appium test suite.

All Appium server / timeout constants are imported from base_config so they
stay in a single source of truth shared with android_config.py.
"""
import os

from base_config import (  # noqa: F401 – re-exported for legacy imports
    APPIUM_HOST,
    APPIUM_PORT,
    APPIUM_URL,
    DEFAULT_WAIT,
    LONG_WAIT,
    ANIMATION_WAIT,
)

# ── Paths ─────────────────────────────────────────────────────────────────────
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
APP_PATH = os.path.join(ROOT_DIR, "build", "ios", "AI Cleaner.app")

# ── App identifiers ───────────────────────────────────────────────────────────
BUNDLE_ID = "ai.cleaner.app"

# ── TestFlight Reinstall ───────────────────────────────────────────────────────
# Set to True (or export REINSTALL_FROM_TESTFLIGHT=true) to:
#   1. Uninstall AI Cleaner from the device before the test session
#   2. Launch TestFlight via Appium and tap "Install"
#   3. Then launch the freshly-installed AI Cleaner for the actual test
REINSTALL_FROM_TESTFLIGHT = os.environ.get("REINSTALL_FROM_TESTFLIGHT", "false").lower() == "true"

# TestFlight bundle ID (Apple system app)
TESTFLIGHT_BUNDLE_ID = "com.apple.TestFlight"

# ── Local IPA Reinstall ────────────────────────────────────────────────────────
# Set REINSTALL_APP_IPA to the absolute path of a signed .ipa file to
# uninstall + reinstall the app before each test session.
# This clears ALL iOS system permissions (Photos, Calendar, Contacts, etc.)
# and gives a completely clean app state — no TestFlight required.
#
# Usage:
#   export REINSTALL_APP_IPA=/path/to/AIClean.ipa
#   python3 -m pytest ...
#
# Leave empty (default) to skip reinstall and only reset the onboarding plist.
REINSTALL_APP_IPA = os.environ.get("REINSTALL_APP_IPA", "")

# ── Skip TestFlight install for analysis_timing test ──────────────────────────
# Set SKIP_TESTFLIGHT_INSTALL=true when TestFlight is NOT available on the
# device.  Instead of uninstall + TestFlight reinstall the driver_analysis
# fixture will:
#   1. Keep the already-installed app
#   2. Reset onboarding state via UserDefaults plist manipulation
#   3. Revoke photo library permission via iOS Settings automation
# This gives the same "first-launch" experience without needing TestFlight.
# Note: timing t=0 is still the moment "Allow Access to All Photos" is tapped.
SKIP_TESTFLIGHT_INSTALL = os.environ.get("SKIP_TESTFLIGHT_INSTALL", "false").lower() == "true"

# ── Device Mode ───────────────────────────────────────────────────────────────
# Switch between simulator and real device by setting USE_REAL_DEVICE = True/False
USE_REAL_DEVICE = True

# ── Simulator Capabilities ────────────────────────────────────────────────────
SIMULATOR_CAPABILITIES = {
    "platformName":    "iOS",
    "automationName":  "XCUITest",
    "deviceName":      "iPhone 16e",
    "udid":            os.environ.get("SIMULATOR_UDID", "YOUR_SIMULATOR_UDID"),
    "platformVersion": "26.3",
    "app":             APP_PATH,
    "bundleId":        BUNDLE_ID,
    # Clean install on every run so onboarding always appears
    "fullReset":       True,
    "noReset":         False,
    "waitForIdleTimeout": 3,
    "shouldTerminateApp": True,
    "newCommandTimeout": 120,
}

# ── Real Device Capabilities ──────────────────────────────────────────────────
# Apple Developer Team ID (10-char alphanumeric).
# Find it in: Xcode > Settings (Cmd+,) > Accounts > click your Apple ID >
#             select the team > the Team ID column shows it.
# Or visit: https://developer.apple.com/account  ->  Membership  ->  Team ID
XCODE_ORG_ID = os.environ.get("XCODE_ORG_ID", "9Y5SC9A9CN")

# Real device UDID – override via DEVICE_UDID env var or update below.
DEVICE_UDID = os.environ.get("DEVICE_UDID", "00008020-001248E6267A002E")

REAL_DEVICE_CAPABILITIES = {
    "platformName":      "iOS",
    "automationName":    "XCUITest",
    "deviceName":        "iPhone",                     # iPhone XR (USB connected)
    "udid":              DEVICE_UDID,
    "platformVersion":   "18.7.8",
    # App is already installed on the device – use bundleId only.
    # Set fullReset=False so Appium does NOT try to reinstall the (unsigned) .app.
    "bundleId":          BUNDLE_ID,
    "fullReset":         False,
    "noReset":           True,
    # WDA signing – required for real device.
    # Leave xcodeOrgId empty and Appium will prompt / fail with a clear message
    # until you supply the correct Team ID above.
    "xcodeOrgId":        XCODE_ORG_ID,
    "xcodeSigningId":    "Apple Development",
    "updatedWDABundleId": f"com.wda.{XCODE_ORG_ID}.WebDriverAgentRunner",
    "usePrebuiltWDA":    True,
    "derivedDataPath":   os.environ.get(
        "WDA_DERIVED_DATA_PATH",
        os.path.expanduser("~/Library/Developer/Xcode/DerivedData/WebDriverAgent-aizkfhpbgsoylzcdnbawutjdtjrn"),
    ),
    "allowProvisioningDeviceRegistration": True,
    "showXcodeLog":      True,
    "waitForIdleTimeout": 3,
    "shouldTerminateApp": True,
    "newCommandTimeout": 120,
}

# ── Active Capabilities ───────────────────────────────────────────────────────
IOS_CAPABILITIES = REAL_DEVICE_CAPABILITIES if USE_REAL_DEVICE else SIMULATOR_CAPABILITIES

# Simulator UDID used for photo seeding (utils/photo_upload.py)
SIMULATOR_UDID = SIMULATOR_CAPABILITIES.get("udid", "")

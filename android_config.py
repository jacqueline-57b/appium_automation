import os
import subprocess

from base_config import (  # noqa: F401 – re-exported for legacy imports
    APPIUM_HOST,
    APPIUM_PORT,
    APPIUM_URL,
    DEFAULT_WAIT,
    LONG_WAIT,
    ANIMATION_WAIT,
)

# ── Device auto-detection ─────────────────────────────────────────────────────
# Priority order:
#   1. ANDROID_UDID environment variable  (export ANDROID_UDID=<serial>)
#   2. First real (non-emulator) device found by adb devices
#   3. First emulator found by adb devices
#   4. Hard-coded fallback "emulator-5554"
def _detect_device_udid() -> str:
    """Return the best available device serial."""
    # 1. Explicit override via environment variable
    env_udid = os.environ.get("ANDROID_UDID", "").strip()
    if env_udid:
        return env_udid

    try:
        result = subprocess.run(
            ["adb", "devices"],
            capture_output=True, text=True, timeout=5,
        )
        lines = result.stdout.strip().splitlines()
        # Each data line: "<serial>\t<state>"
        devices = [
            line.split("\t")[0].strip()
            for line in lines[1:]       # skip header "List of devices attached"
            if "\tdevice" in line       # only "device" state, skip offline/unauthorized
        ]
        real   = [d for d in devices if not d.startswith("emulator")]
        emulators = [d for d in devices if d.startswith("emulator")]
        if real:
            return real[0]
        if emulators:
            return emulators[0]
    except Exception:
        pass

    return "emulator-5554"          # hard-coded last resort

ANDROID_DEVICE_UDID = _detect_device_udid()

# ── App ───────────────────────────────────────────────────────────────────────
# The app is pre-installed on the device.
# App data is cleared via  adb shell pm clear  before each session.
ANDROID_APP_PACKAGE  = "ai.storage.cleaner.app"
ANDROID_APP_ACTIVITY = "ai.cleaner.app.MainActivity"

# ── Capabilities ──────────────────────────────────────────────────────────────
ANDROID_CAPABILITIES = {
    "platformName":        "Android",
    "automationName":      "UiAutomator2",
    "deviceName":          "Android",
    "udid":                ANDROID_DEVICE_UDID,
    "appPackage":          ANDROID_APP_PACKAGE,
    "appActivity":         ANDROID_APP_ACTIVITY,
    # App is already installed – do NOT reinstall / wipe on every run.
    # Data is cleared manually via adb pm clear in conftest.py.
    "noReset":             True,
    "fullReset":           False,
    "newCommandTimeout":   120,
    "waitForIdleTimeout":  3,
    "autoGrantPermissions": True,   # accept OS permission dialogs automatically
    # Keep the screen on throughout the session so real-device USB never drops.
    "keepScreenOn":        True,
}


def clear_app_data():
    """
    Clear the app's data and cache via adb so onboarding always shows on launch.
    Equivalent to Settings → Apps → AI Cleaner → Clear Data.
    """
    result = subprocess.run(
        ["adb", "-s", ANDROID_DEVICE_UDID, "shell", "pm", "clear", ANDROID_APP_PACKAGE],
        capture_output=True, text=True,
    )
    return result.returncode == 0, result.stdout.strip() or result.stderr.strip()

"""
utils/ios_device.py
-------------------
Device-level app management utilities for real iOS devices.

Uses ``xcrun devicectl`` (Xcode 15+) to install, uninstall, and query apps
on a USB-connected real device without going through Appium.

Importing from here keeps conftest.py thin – all device-management logic
lives in one place that non-fixture code (e.g. test_analysis_timing.py)
can also import directly.
"""
import json
import logging
import os
import pathlib
import subprocess
import tempfile
import time

logger = logging.getLogger(__name__)


# ── Private helpers ───────────────────────────────────────────────────────────

def _run_devicectl_json(args: list) -> dict:
    """Run ``xcrun devicectl <args>`` with ``--json-output`` and return parsed JSON.

    Writes output to a temporary file (required by devicectl), parses it, then
    cleans up.  Returns an empty dict on any error so callers can use
    ``.get()`` safely without extra try/except blocks.
    """
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
        tmp_path = tmp.name
    try:
        result = subprocess.run(
            ["xcrun", "devicectl"] + args + ["--json-output", tmp_path],
            capture_output=True, text=True, timeout=20,
        )
        if result.returncode == 0 and os.path.exists(tmp_path):
            with open(tmp_path) as f:
                return json.load(f)
        logger.debug("devicectl non-zero exit (%d): %s", result.returncode, result.stderr.strip())
    except Exception as exc:
        logger.warning("_run_devicectl_json failed: %s", exc)
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
    return {}


# ── Public API ────────────────────────────────────────────────────────────────

def is_app_installed_on_device(bundle_id: str, udid: str) -> bool:
    """Return True if *bundle_id* is installed on the device.

    Uses ``xcrun devicectl device info apps`` (text output) and checks for the
    bundle ID in stdout.  Returns False on any error.
    """
    result = subprocess.run(
        ["xcrun", "devicectl", "device", "info", "apps",
         "--device", udid, "--bundle-id", bundle_id],
        capture_output=True, text=True,
    )
    installed = result.returncode == 0 and bundle_id in result.stdout
    logger.info(
        "is_app_installed_on_device(%s): returncode=%d → %s",
        bundle_id, result.returncode, installed,
    )
    return installed


def uninstall_app_from_device(bundle_id: str, udid: str) -> None:
    """Uninstall *bundle_id* from the real device.

    Silently ignores non-zero exit (devicectl exits non-zero when the app is
    not installed, which is an acceptable state here).
    """
    logger.info("Uninstalling %s from device %s…", bundle_id, udid)
    result = subprocess.run(
        ["xcrun", "devicectl", "device", "uninstall", "app",
         "--device", udid, bundle_id],
        capture_output=True, text=True,
    )
    if result.returncode == 0:
        last_line = (result.stdout.strip().splitlines() or ["OK"])[-1].strip()
        logger.info("Uninstall succeeded: %s", last_line)
    else:
        last_line = (result.stderr.strip() or result.stdout.strip()).splitlines()[-1].strip()
        logger.warning("Uninstall note: %s", last_line)
    time.sleep(2)


def install_app_on_device(ipa_path: str, udid: str) -> None:
    """Install a signed .ipa onto the real device via ``xcrun devicectl``.

    Faster than TestFlight (~10–20 s); does not require a network download.
    Raises ``FileNotFoundError`` if the IPA is missing, ``RuntimeError`` if
    the install command fails.
    """
    if not pathlib.Path(ipa_path).exists():
        raise FileNotFoundError(
            f"IPA not found at {ipa_path!r}. "
            "Set REINSTALL_APP_IPA to the correct absolute path."
        )
    logger.info("Installing %s on device %s…", ipa_path, udid)
    result = subprocess.run(
        ["xcrun", "devicectl", "device", "install", "app",
         "--device", udid, ipa_path],
        capture_output=True, text=True,
    )
    if result.returncode == 0:
        logger.info("Install succeeded: %s", result.stdout.strip())
    else:
        raise RuntimeError(
            f"Failed to install {ipa_path!r} on device {udid!r}.\n"
            f"stdout: {result.stdout.strip()}\n"
            f"stderr: {result.stderr.strip()}"
        )
    time.sleep(3)  # give iOS time to register the new install


def get_app_version_info(bundle_id: str, udid: str) -> dict:
    """Return version metadata for an installed app on a real device.

    Parses ``xcrun devicectl device info apps --json-output`` and matches on
    ``bundleIdentifier``.  Values come from the app's Info.plist:

        build_version  – CFBundleShortVersionString  e.g. "5.7"
        build_number   – CFBundleVersion             e.g. "2000"

    Returns ``{"build_version": "unknown", "build_number": "unknown"}`` on any
    error so callers can always proceed safely.
    """
    fallback = {"build_version": "unknown", "build_number": "unknown"}
    try:
        data = _run_devicectl_json(["device", "info", "apps", "--device", udid])
        for app in data.get("result", {}).get("apps", []):
            if app.get("bundleIdentifier") == bundle_id:
                info = {
                    "build_version": app.get("version",       "unknown"),
                    "build_number":  app.get("bundleVersion", "unknown"),
                }
                logger.info(
                    "get_app_version_info(%s): version=%s  build=%s",
                    bundle_id, info["build_version"], info["build_number"],
                )
                return info
        logger.warning("get_app_version_info: %s not found in device app list", bundle_id)
    except Exception as exc:
        logger.warning("get_app_version_info failed: %s", exc)
    return fallback


def get_app_build_number(bundle_id: str, udid: str) -> str:
    """Convenience wrapper – returns only the CFBundleVersion string."""
    return get_app_version_info(bundle_id, udid)["build_number"]


def get_device_info(udid: str) -> dict:
    """Return hardware metadata for a USB-connected real iOS device.

    Parses ``xcrun devicectl list devices --json-output`` and matches on
    ``hardwareProperties.udid``.

    Returns::

        {
            "device_model": "iPhone XR",  # hardwareProperties.marketingName
            "os_version":   "18.7.8",     # deviceProperties.osVersionNumber
        }

    Returns ``{"device_model": "unknown", "os_version": "unknown"}`` on any
    error so callers can always proceed safely.
    """
    fallback = {"device_model": "unknown", "os_version": "unknown"}
    try:
        data = _run_devicectl_json(["list", "devices"])
        for device in data.get("result", {}).get("devices", []):
            hw = device.get("hardwareProperties", {})
            dp = device.get("deviceProperties", {})
            if hw.get("udid", "").upper() == udid.upper():
                info = {
                    "device_model": hw.get("marketingName", "unknown"),
                    "os_version":   dp.get("osVersionNumber", "unknown"),
                }
                logger.info(
                    "get_device_info(%s): model=%s  os=%s",
                    udid, info["device_model"], info["os_version"],
                )
                return info
        logger.warning("get_device_info: UDID %s not found in devicectl list", udid)
    except Exception as exc:
        logger.warning("get_device_info failed: %s", exc)
    return fallback

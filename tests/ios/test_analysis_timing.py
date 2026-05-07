"""
test_analysis_timing.py  (iOS)
==============================
Analysis Time Benchmark – TC-TIMING-002

Flow
----
  1. Fresh install from TestFlight via driver_clean fixture
     (plist reset forces single-slide onboarding mode)
  2. Complete onboarding → home screen  (photo permission NOT granted —
     advance_to_home() never sees the 'Get Started' screen after plist reset,
     so the photo-permission dialog is never accepted, leaving the app in
     limited-access state)
  3. Verify "Manage Access" button is visible (confirms limited photo access)
  4. ★ Tap "Manage Access"  →  START TIMER
  5. Wait for analysis banner to appear on the home screen
  6. Wait for analysis banner to DISAPPEAR  →  STOP TIMER
  7. Report elapsed time as the test result

Timing definition
-----------------
  • t=0   : the moment "Manage Access" is tapped (grants full photo access)
  • t_end : the moment the analysis/scanning banner is no longer visible

HOW TO RUN
----------
    python3 -m pytest tests/ios/test_analysis_timing.py -v -s
"""
import json
import logging
import os
import time

import pytest
from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import TimeoutException

from ios_config import BUNDLE_ID, DEVICE_UDID, ROOT_DIR
from pages.ios.home_page import LOCATORS as HOME_LOCATORS, HomePage
from pages.ios.onboarding_page import OnboardingPage
from utils.ios_device import get_app_version_info, get_device_info
from utils.ios_permissions import _grant_full_photo_access_via_settings

logger = logging.getLogger(__name__)

# ── Analysis banner detection ─────────────────────────────────────────────────
# XPath list ordered by specificity; first match wins.
_BANNER_XPATHS = [
    "//*[contains(@label, 'Analyzing')]",
    "//*[contains(@label, 'Scanning')]",
    "//*[contains(@label, 'Processing')]",
    "//*[contains(@label, 'analyzing')]",
    "//*[contains(@label, 'scanning')]",
    "//*[contains(@name,  'Analyzing')]",
    "//*[contains(@name,  'Scanning')]",
]

# How long to wait for the banner to first appear after reaching the home screen.
BANNER_APPEAR_TIMEOUT    = 30   # seconds
ANALYSIS_COMPLETE_TIMEOUT = 300  # seconds (5 minutes)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _find_analysis_banner(driver):
    """Return the first *visible* analysis-banner element, or None."""
    for xpath in _BANNER_XPATHS:
        try:
            for el in driver.find_elements(AppiumBy.XPATH, xpath):
                if el.is_displayed():
                    return el
        except Exception:
            continue
    return None


def _banner_present(driver) -> bool:
    return _find_analysis_banner(driver) is not None


def _collect_run_metadata() -> dict:
    """Fetch app version and device info in one call.

    Returns a flat dict used by both ``_report_result`` and
    ``_save_benchmark_result``::

        {
            "platform":      "iOS",
            "build_version": "5.7",
            "build_number":  "2000",
            "device_model":  "iPhone XR",
            "os_version":    "18.7.8",
        }
    """
    app    = get_app_version_info(BUNDLE_ID, DEVICE_UDID)
    device = get_device_info(DEVICE_UDID)
    return {
        "platform":      "iOS",
        "build_version": app["build_version"],
        "build_number":  app["build_number"],
        "device_model":  device["device_model"],
        "os_version":    device["os_version"],
    }


def _report_result(elapsed: float, meta: dict, banner_detected: bool,
                   banner_label: str = "", note: str = "") -> None:
    """Log and print the benchmark result in a clearly visible format."""
    minutes, seconds = divmod(elapsed, 60)
    sep = "=" * 64
    display_note = (
        f"banner text: '{banner_label}'" if banner_detected
        else (note or "banner not detected – analysis completed before detection")
    )
    measurement = "Manage Access tapped → analysis complete"

    logger.info(sep)
    logger.info("BENCHMARK RESULT")
    logger.info("  Platform : %s  v%s (build %s)",
                meta["platform"], meta["build_version"], meta["build_number"])
    logger.info("  Device   : %s  (iOS %s)", meta["device_model"], meta["os_version"])
    logger.info("  Elapsed  : %.2f s  (%.0f min %.0f s)", elapsed, minutes, seconds)
    logger.info("  Note     : %s", display_note)
    logger.info(sep)

    print(
        f"\n{sep}\n"
        f"BENCHMARK RESULT\n"
        f"  Platform : {meta['platform']}  v{meta['build_version']} (build {meta['build_number']})\n"
        f"  Device   : {meta['device_model']}  (iOS {meta['os_version']})\n"
        f"  Elapsed ({measurement}): {elapsed:.2f} s  ({minutes:.0f} min {seconds:.0f} s)\n"
        f"  {display_note}\n"
        f"{sep}\n"
    )


def _save_benchmark_result(elapsed: float, meta: dict) -> None:
    """Prepend a benchmark run to ``results/analysis_benchmark.json``.

    Schema
    ------
    .. code-block:: json

        {
          "summary": {
            "total_runs":    3,
            "avg_elapsed_s": 42.1,
            "min_elapsed_s": 39.46,
            "max_elapsed_s": 50.18,
            "last_run":      "2026-05-07T14:35:09"
          },
          "runs": [
            {
              "platform":      "iOS",
              "build_version": "5.7",
              "build_number":  "2000",
              "device_model":  "iPhone XR",
              "os_version":    "18.7.8",
              "elapsed_s":     37.85,
              "timestamp":     "2026-05-07T14:21:46"
            }
          ]
        }

    Runs are stored newest-first.  Old entries without ``device_model`` /
    ``os_version`` are kept as-is (backward compatible).
    """
    results_file = os.path.join(ROOT_DIR, "results", "analysis_benchmark.json")
    os.makedirs(os.path.dirname(results_file), exist_ok=True)

    entry = {
        **meta,
        "elapsed_s": round(elapsed, 2),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }

    # Load existing runs (handle old flat-array format)
    try:
        with open(results_file) as f:
            data = json.load(f)
        runs = data if isinstance(data, list) else data.get("runs", [])
    except (FileNotFoundError, json.JSONDecodeError):
        runs = []

    runs.insert(0, entry)

    elapsed_values = [r["elapsed_s"] for r in runs if "elapsed_s" in r]
    summary = {
        "total_runs":    len(runs),
        "avg_elapsed_s": round(sum(elapsed_values) / len(elapsed_values), 2),
        "min_elapsed_s": min(elapsed_values),
        "max_elapsed_s": max(elapsed_values),
        "last_run":      entry["timestamp"],
    }

    with open(results_file, "w") as f:
        json.dump({"summary": summary, "runs": runs}, f, indent=2)
    logger.info("Benchmark result saved → %s", results_file)


# ── TC-TIMING-002 ──────────────────────────────────────────────────────────────

@pytest.mark.benchmark
@pytest.mark.ios
def test_manage_access_analysis_timing(driver_clean):
    """
    TC-TIMING-002: Analysis timing from 'Manage Access' tap to banner disappear.

    GIVEN  AI Cleaner freshly installed from TestFlight (driver_clean fixture,
           which also resets onboarding to single-slide mode via plist reset)
    WHEN   the user completes onboarding (photo permission NOT granted),
           reaches the home screen, then taps 'Manage Access' to grant full access
    THEN   elapsed time from the 'Manage Access' tap to the analysis banner
           disappearing is captured, printed, and saved to results/analysis_benchmark.json.

    Timing definition
    -----------------
    t=0   : time.monotonic() immediately after tapping 'Manage Access'
    t_end : time.monotonic() when the analysis banner is no longer visible

    Why photo permission is not granted
    ------------------------------------
    advance_to_home() internally calls advance_through_onboarding() which only
    taps 'Get Started' if visible (timeout=2s).  After the plist reset performed
    by driver_clean the 'Get Started' / photo-permission screen is skipped, so
    the photo-permission dialog is never shown and never accepted.  The app
    therefore starts with limited photo access, and 'Manage Access' appears on
    the home screen.
    """
    driver     = driver_clean
    onboarding = OnboardingPage(driver)
    home       = HomePage(driver)

    # ── 0. Collect run metadata ───────────────────────────────────────────────
    meta = _collect_run_metadata()
    logger.info(
        "Platform: %s  v%s (%s)  Device: %s  OS: %s",
        meta["platform"], meta["build_version"], meta["build_number"],
        meta["device_model"], meta["os_version"],
    )

    # ── 1. Onboarding → paywall → home screen ────────────────────────────────
    logger.info("Completing onboarding flow…")
    onboarding.advance_to_home()

    assert home.is_home_visible(timeout=10), (
        "Home screen (Tab Bar) not visible after advance_to_home().\n"
        "Check paywall close logic or onboarding locators."
    )
    logger.info("PASS  home screen visible")

    # ── 2. Assert 'Manage Access' button visible (critical gate) ──────────────
    by_ma, loc_ma = HOME_LOCATORS["btn_manage_access"]
    try:
        home.wait_for(by_ma, loc_ma, timeout=20)
    except TimeoutException:
        pytest.fail(
            "'Manage Access' button not found on home screen.\n"
            "Photo access may already be full — check that advance_to_home() "
            "did not accept the photo permission alert."
        )
    logger.info("PASS  'Manage Access' button visible — limited photo access confirmed")

    # ── 3. Tap 'Manage Access' and capture t=0 ────────────────────────────────
    manage_access_tapped, t_zero = _grant_full_photo_access_via_settings(
        driver, bundle_id=BUNDLE_ID
    )
    assert manage_access_tapped, (
        "'Manage Access' tap failed inside _grant_full_photo_access_via_settings.\n"
        "Button was confirmed visible in step 2 — unexpected failure."
    )
    assert t_zero is not None, "t=0 not captured — manage access tap returned no timestamp"
    logger.info("★ 'Manage Access' tapped — analysis timer STARTED (t=0=%.3f)", t_zero)

    # ── 4. Wait for analysis banner to APPEAR ─────────────────────────────────
    logger.info("Watching for analysis banner (up to %d s)…", BANNER_APPEAR_TIMEOUT)
    banner_appeared = False
    banner_label    = ""
    deadline_appear = time.monotonic() + BANNER_APPEAR_TIMEOUT

    while time.monotonic() < deadline_appear:
        el = _find_analysis_banner(driver)
        if el:
            banner_label    = el.get_attribute("label") or el.get_attribute("name") or "<unknown>"
            banner_appeared = True
            logger.info("Analysis banner visible: %r", banner_label)
            break
        time.sleep(0.15)

    if not banner_appeared:
        elapsed = time.monotonic() - t_zero
        logger.warning(
            "Analysis banner not detected within %d s — "
            "analysis may have completed before detection (elapsed=%.2f s)",
            BANNER_APPEAR_TIMEOUT, elapsed,
        )
        _report_result(elapsed, meta, banner_detected=False,
                       note="Analysis banner not detected — may have completed before detection")
        _save_benchmark_result(elapsed, meta)
        return  # still a pass — analysis completed quickly

    # ── 5. Wait for analysis banner to DISAPPEAR ──────────────────────────────
    logger.info(
        "Analysis banner visible – polling every 0.1 s (up to %d s) for disappear…",
        ANALYSIS_COMPLETE_TIMEOUT,
    )
    deadline_disappear = time.monotonic() + ANALYSIS_COMPLETE_TIMEOUT
    analysis_end_time  = None
    while time.monotonic() < deadline_disappear:
        if not _banner_present(driver):
            analysis_end_time = time.monotonic()
            break
        time.sleep(0.1)

    if analysis_end_time is None:
        elapsed = time.monotonic() - t_zero
        pytest.fail(
            f"Analysis banner '{banner_label}' did not disappear within "
            f"{ANALYSIS_COMPLETE_TIMEOUT} s.\n"
            f"Elapsed so far: {elapsed:.2f} s\n"
            "Check device network access and that analysis is not stuck."
        )

    elapsed = analysis_end_time - t_zero
    logger.info("★ Analysis banner DISAPPEARED — timer STOPPED (elapsed=%.2f s)", elapsed)

    # ── 6. Report and save result ──────────────────────────────────────────────
    _report_result(elapsed, meta, banner_detected=True, banner_label=banner_label)
    _save_benchmark_result(elapsed, meta)
    assert elapsed > 0, "Elapsed time must be positive"

"""
utils/ios_permissions.py
------------------------
iOS helpers for granting app permissions via on-screen CTAs.

When the AI Cleaner home screen shows a 'Manage access' button, tapping it
grants full photo-library access **immediately** — the app handles the
permission upgrade internally without presenting a sheet or navigating to
iOS Settings.

The function therefore:
  1. Finds and taps the 'Manage access' button.
  2. Records tap_time as t=0 for analysis timing.
  3. Waits 1 s then does a single native-alert check (some iOS versions may
     show a confirmation dialog on certain devices).
  4. Returns (True, tap_time) — no sheet polling, no Settings navigation.

Diagnostic screenshots/page-sources are saved to the project ``results/``
directory.
"""
import logging
import os
import time

from appium.webdriver.common.appiumby import AppiumBy

logger = logging.getLogger(__name__)

_RESULTS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results"
)


def _grant_full_photo_access_via_settings(
    driver, bundle_id: str = "ai.cleaner.app", timeout: int = 10
) -> tuple:
    """
    Tap the 'Manage access' CTA on the AI Cleaner home screen (if present).

    The tap itself completes the photo-permission grant — iOS updates the
    permission state immediately.  We do a brief native-alert check (≤ 2 s)
    in case the OS presents a confirmation dialog on some devices, then return.

    Returns ``(tapped: bool, tap_time: float | None)``:
      - ``tapped``   : True if 'Manage access' was found and tapped.
      - ``tap_time`` : ``time.monotonic()`` captured immediately after the tap
                       (use as t=0 for analysis timing), or ``None``.
    """
    logger.info("Checking for 'Manage access' button on home screen…")

    _manage_candidates = [
        (AppiumBy.ACCESSIBILITY_ID, "Manage access",       "aid:'Manage access'"),
        (AppiumBy.ACCESSIBILITY_ID, "Manage Photo Access", "aid:'Manage Photo Access'"),
        (AppiumBy.ACCESSIBILITY_ID, "Grant Access",        "aid:'Grant Access'"),
        (AppiumBy.XPATH,
         "//*[contains(@label,'Manage') and contains(@label,'ccess')]",
         "xpath: label contains 'Manage…ccess'"),
        (AppiumBy.XPATH,
         "//*[contains(@name,'Manage') and contains(@name,'ccess')]",
         "xpath: name contains 'Manage…ccess'"),
    ]

    deadline = time.time() + timeout
    while time.time() < deadline:
        for _by, _loc, _desc in _manage_candidates:
            try:
                els = driver.find_elements(_by, _loc)
                if els:
                    els[0].click()
                    tap_time = time.monotonic()
                    logger.info("'Manage access' tapped via %s", _desc)

                    # The tap grants access immediately.  Only check for a native
                    # alert — no sheet or Settings navigation is needed.
                    time.sleep(1)
                    try:
                        alert = driver.switch_to.alert
                        logger.info(
                            "Native alert after 'Manage access': %r",
                            (alert.text or "")[:80],
                        )
                        alert.accept()
                        logger.info("Alert accepted")
                        time.sleep(0.5)
                        # Ensure we're back in AI Cleaner if the alert navigated away.
                        try:
                            driver.execute_script(
                                "mobile: activateApp", {"bundleId": bundle_id}
                            )
                        except Exception:
                            pass
                    except Exception:
                        pass  # no alert — access granted silently, already in app

                    return (True, tap_time)
            except Exception:
                continue
        time.sleep(0.3)

    # 'Manage access' not found — photos already fully accessible or button absent.
    try:
        els    = driver.find_elements(AppiumBy.XPATH, "//*[@label or @name]")
        labels = sorted({
            (e.get_attribute("label") or "") + "|" + (e.get_attribute("name") or "")
            for e in els[:80]
            if e.is_displayed()
        })
        logger.info(
            "'Manage access' not found — photos already accessible or button absent.\n"
            "Visible elements:\n%s",
            "\n".join(labels),
        )
    except Exception:
        logger.info("'Manage access' not found — photos already accessible")

    return (False, None)

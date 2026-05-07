"""
utils/testflight.py
-------------------
TestFlight automation utilities: install the latest build of an app via
the TestFlight iOS app using Appium, and dismiss the post-install
"From the Developer" overlay.

These helpers were extracted from tests/ios/conftest.py so that both
the conftest fixtures and test files (e.g. test_analysis_timing.py) can
import them without creating cross-test-module dependencies.

Diagnostic screenshots/page-sources are saved to ``results/``.
"""
import logging
import os
import subprocess
import time

from appium import webdriver
from appium.options.ios import XCUITestOptions
from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

logger = logging.getLogger(__name__)

# Results directory for diagnostic dumps
_RESULTS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results"
)


# ── Internal helpers ──────────────────────────────────────────────────────────

def _wait_for_element(driver, by, loc, timeout=20):
    """Return element or None (never raises)."""
    try:
        return WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((by, loc))
        )
    except (TimeoutException, NoSuchElementException):
        return None


def _tap_if_present(driver, by, loc, timeout=10) -> bool:
    """Tap element if visible; return True on success."""
    el = _wait_for_element(driver, by, loc, timeout)
    if el:
        try:
            el.click()
            return True
        except Exception:
            pass
    return False


def _wait_for_app_ready(driver, timeout=15):
    """
    Wait for the app to show any recognisable initial UI screen.

    Replaces a fixed time.sleep() after app launch.  Polls for onboarding,
    GDPR consent, or home screen anchors.  Returns as soon as one is visible
    or after *timeout* seconds (with a warning).
    """
    anchors = [
        (AppiumBy.ACCESSIBILITY_ID, "Get Started"),
        (AppiumBy.ACCESSIBILITY_ID, "Continue"),
        (AppiumBy.ACCESSIBILITY_ID, "Consent"),
        (AppiumBy.ACCESSIBILITY_ID, "Tab Bar"),
    ]
    start = time.time()
    deadline = start + timeout
    while time.time() < deadline:
        for by, loc in anchors:
            try:
                els = driver.find_elements(by, loc)
                if els and els[0].is_displayed():
                    elapsed = time.time() - start
                    logger.info("App ready – '%s' visible after %.1fs", loc, elapsed)
                    return
            except Exception:
                pass
        time.sleep(0.5)
    logger.warning("App UI not detected within %ds – proceeding anyway", timeout)


def _dismiss_system_alerts_and_wait(driver, timeout=30):
    """
    Dismiss any iOS system alerts (ATT, notifications, etc.) that appear after
    a fresh install, then wait until at least one app UI element is visible.

    Does NOT tap any in-app buttons (Get Started / Continue / Consent).
    All onboarding navigation is left to advance_through_onboarding() in the test.

    Returns True once app UI is visible, False on timeout.
    """
    app_ready_anchors = [
        (AppiumBy.ACCESSIBILITY_ID, "Get Started"),
        (AppiumBy.ACCESSIBILITY_ID, "Continue"),
        (AppiumBy.ACCESSIBILITY_ID, "Tab Bar"),
    ]
    start = time.time()
    deadline = start + timeout
    while time.time() < deadline:
        try:
            alert = driver.switch_to.alert
            logger.info("[driver_clean] System alert dismissed: %.60s", alert.text)
            alert.dismiss()
            time.sleep(0.3)
            continue
        except Exception:
            pass

        for by, loc in app_ready_anchors:
            try:
                if driver.find_elements(by, loc):
                    elapsed = time.time() - start
                    logger.info(
                        "[driver_clean] App ready – '%s' visible after %.1fs", loc, elapsed
                    )
                    return True
            except Exception:
                pass
        time.sleep(0.5)

    logger.warning("[driver_clean] App UI not detected within %ds – proceeding anyway", timeout)
    return False


def _build_testflight_capabilities(real_device_caps: dict, testflight_bundle_id: str) -> dict:
    """
    Build Appium capabilities for a TestFlight session.
    Reuses all WDA-signing fields from *real_device_caps* but switches
    the bundleId to TestFlight and ensures the app is actively launched.
    """
    caps = dict(real_device_caps)
    caps["bundleId"]           = testflight_bundle_id
    caps["fullReset"]          = False
    caps["noReset"]            = True
    caps["shouldTerminateApp"] = True
    caps["usePrebuiltWDA"]     = True
    caps["wdaLaunchTimeout"]   = 120000
    caps["newCommandTimeout"]  = 2400   # 40 min – large app downloads can be slow
    return caps


# ── Public API ────────────────────────────────────────────────────────────────

def install_from_testflight(
    app_name: str,
    appium_url: str,
    real_device_caps: dict,
    testflight_bundle_id: str,
    bundle_id: str,
    device_udid: str,
) -> bool:
    """
    Launch TestFlight via Appium, navigate to the *app_name* detail page,
    tap 'Install' (or 'Update'), and wait for installation to complete.

    Returns True on success, False otherwise.

    Args:
        app_name:             Display name of the app in TestFlight (e.g. "AI Cleaner").
        appium_url:           Appium server URL.
        real_device_caps:     REAL_DEVICE_CAPABILITIES dict from ios_config.py.
        testflight_bundle_id: Bundle ID of the TestFlight app.
        bundle_id:            Bundle ID of the app being installed.
        device_udid:          UDID of the target real device.
    """
    logger.info("=== Starting TestFlight install for '%s' ===", app_name)
    _install_t0 = time.monotonic()

    caps = _build_testflight_capabilities(real_device_caps, testflight_bundle_id)
    options = XCUITestOptions()
    options.load_capabilities(caps)

    tf_driver = None
    try:
        tf_driver = webdriver.Remote(appium_url, options=options)
        tf_driver.implicitly_wait(0)

        logger.info("Waiting for TestFlight home screen to load…")
        _wait_for_element(tf_driver, AppiumBy.CLASS_NAME, "XCUIElementTypeCell", timeout=15)

        # ── Ensure TestFlight is in the foreground ─────────────────────────────
        try:
            current = tf_driver.current_package
        except Exception:
            current = "unknown"
        logger.info("Current app after session start: %s", current)

        if current != testflight_bundle_id:
            logger.info("Not on TestFlight – activating %s…", testflight_bundle_id)
            try:
                tf_driver.execute_script(
                    "mobile: activateApp", {"bundleId": testflight_bundle_id}
                )
                time.sleep(2)
            except Exception as exc:
                logger.warning("mobile: activateApp failed: %s", exc)

        # ── Dismiss any alert (e.g. network error, sign-in prompt) ────────────
        try:
            alert = tf_driver.switch_to.alert
            alert.dismiss()
            logger.info("Dismissed initial alert in TestFlight")
            time.sleep(1)
        except Exception:
            pass

        # ── Navigate to the app detail page ───────────────────────────────────
        logger.info("Locating '%s' App View in TestFlight (including off-screen)…", app_name)

        app_view_xpath = (
            f"//XCUIElementTypeOther[@name='App View']"
            f"[contains(@label, '{app_name}')]"
        )
        cell_xpath = f"//XCUIElementTypeCell[contains(@name, '{app_name}')]"

        app_view_el = None
        for attempt, xpath in enumerate([app_view_xpath, cell_xpath], start=1):
            try:
                app_view_el = WebDriverWait(tf_driver, 15).until(
                    EC.presence_of_element_located((AppiumBy.XPATH, xpath))
                )
                logger.info("Found '%s' element via XPath attempt %d", app_name, attempt)
                break
            except (TimeoutException, NoSuchElementException):
                logger.warning("XPath attempt %d failed: %s", attempt, xpath)

        if not app_view_el:
            logger.warning("Could not locate '%s' in TestFlight app list.", app_name)
            try:
                src = tf_driver.page_source
                import tempfile as _tmp, re as _re
                os.makedirs(_RESULTS_DIR, exist_ok=True)
                with _tmp.NamedTemporaryFile(
                    mode="w", suffix="_testflight.xml",
                    delete=False, dir=_RESULTS_DIR,
                ) as f:
                    f.write(src)
                logger.warning("Full page source saved to: %s", f.name)
                # Log only cell/app names — far more readable than raw XML.
                cells = _re.findall(r'XCUIElementTypeCell[^>]*?name="([^"]+)"', src)
                if cells:
                    logger.warning(
                        "Visible TestFlight cells:\n  %s", "\n  ".join(cells[:20])
                    )
            except Exception:
                pass
            return False

        # Tap the App View to navigate to the detail page
        logger.info("Tapping App View to open '%s' detail page…", app_name)
        app_view_el.click()

        # Wait for the action button (INSTALL/UPDATE/OPEN) to be visible
        _action_labels = ("INSTALL", "Install", "UPDATE", "Update", "OPEN", "Open")
        _action_deadline = time.time() + 15
        _action_ready = False
        while time.time() < _action_deadline and not _action_ready:
            for _lbl in _action_labels:
                if tf_driver.find_elements(AppiumBy.ACCESSIBILITY_ID, _lbl):
                    logger.info("Detail page ready: '%s' button visible", _lbl)
                    _action_ready = True
                    break
            if not _action_ready:
                time.sleep(0.5)
        if not _action_ready:
            logger.warning("Action button not found within 15s – proceeding anyway")

        # Dismiss any alert on the detail page
        for _ in range(2):
            try:
                alert = tf_driver.switch_to.alert
                logger.info("Alert on detail page: %s – accepting", alert.text)
                alert.accept()
                time.sleep(1)
            except Exception:
                break

        # ── Tap Install / Update on the detail page ───────────────────────────
        logger.info("Looking for Install/Update button on detail page…")
        installed = False

        # All known TestFlight action-button labels (ordered by probability).
        # "Test" / "GET" appear on some builds/locales; ALL-CAPS variants are
        # common on older TestFlight versions.
        _install_candidates = [
            "INSTALL", "Install",
            "UPDATE",  "Update",
            "Test",    "TEST",
            "GET",
        ]

        # Strategy 1: accessibility ID — fastest, works when label is exact.
        for _lbl in _install_candidates:
            if _tap_if_present(tf_driver, AppiumBy.ACCESSIBILITY_ID, _lbl, timeout=5):
                logger.info("Tapped '%s' button (accessibility ID)", _lbl)
                installed = True
                break

        # Strategy 2: XPath on XCUIElementTypeButton — catches label variants
        # that don't match exactly via accessibility ID.
        if not installed:
            _btn_xpath = (
                "//XCUIElementTypeButton["
                "@name='INSTALL' or @name='Install' or "
                "@name='UPDATE'  or @name='Update'  or "
                "@name='Test'    or @name='TEST'    or "
                "@name='GET'"
                "]"
            )
            el = _wait_for_element(tf_driver, AppiumBy.XPATH, _btn_xpath, timeout=8)
            if el:
                try:
                    el.click()
                    logger.info("Tapped Install/Update via XCUIElementTypeButton XPath")
                    installed = True
                except Exception as _xe:
                    logger.info("XPath button found but tap failed: %s", _xe)

        # Strategy 3: scroll down and retry — button may be below the fold on
        # smaller devices.
        if not installed:
            logger.info("Button not found above fold — scrolling down and retrying…")
            try:
                tf_driver.execute_script("mobile: scroll", {"direction": "down"})
                time.sleep(1)
            except Exception:
                pass
            for _lbl in _install_candidates:
                if _tap_if_present(tf_driver, AppiumBy.ACCESSIBILITY_ID, _lbl, timeout=3):
                    logger.info("Tapped '%s' button after scroll", _lbl)
                    installed = True
                    break

        # "Open" means app is already installed – uninstall then retry.
        if not installed:
            from utils.ios_device import uninstall_app_from_device
            for open_label in ("OPEN", "Open"):
                open_el = _wait_for_element(
                    tf_driver, AppiumBy.ACCESSIBILITY_ID, open_label, timeout=3
                )
                if open_el:
                    logger.info(
                        "'%s' found – app already installed; uninstalling first…", open_label
                    )
                    uninstall_app_from_device(bundle_id, device_udid)
                    time.sleep(2)
                    try:
                        back_els = tf_driver.find_elements(AppiumBy.ACCESSIBILITY_ID, "Apps")
                        if back_els:
                            back_els[0].click()
                            time.sleep(2)
                    except Exception:
                        pass
                    try:
                        app_view_el2 = WebDriverWait(tf_driver, 10).until(
                            EC.presence_of_element_located((AppiumBy.XPATH, app_view_xpath))
                        )
                        app_view_el2.click()
                        time.sleep(2)
                    except Exception as e2:
                        logger.warning("Re-navigation after uninstall failed: %s", e2)
                        return False
                    for _lbl2 in ("INSTALL", "Install", "Test"):
                        if _tap_if_present(
                            tf_driver, AppiumBy.ACCESSIBILITY_ID, _lbl2, timeout=8
                        ):
                            logger.info("Tapped '%s' after uninstall+refresh", _lbl2)
                            installed = True
                            break
                    break

        if not installed:
            # Save full page source to results/ for debugging, but only log a
            # concise summary — not 6000 chars of raw XML — to keep logs readable.
            logger.warning(
                "Could not find Install/Update/Test/GET button on TestFlight detail page."
            )
            try:
                src = tf_driver.page_source
                import tempfile as _tmp
                os.makedirs(_RESULTS_DIR, exist_ok=True)
                with _tmp.NamedTemporaryFile(
                    mode="w", suffix="_testflight_detail.xml",
                    delete=False, dir=_RESULTS_DIR,
                ) as f:
                    f.write(src)
                logger.warning("Full detail page source saved to: %s", f.name)

                # Log only the visible button names so it's easy to spot the
                # correct label without wading through the full XML.
                import re as _re
                btn_names = _re.findall(
                    r'XCUIElementTypeButton[^>]*?(?:name|label)="([^"]+)"', src
                )
                if btn_names:
                    logger.warning(
                        "Visible XCUIElementTypeButton names on detail page:\n  %s",
                        "\n  ".join(btn_names[:20]),
                    )
                else:
                    logger.warning("No XCUIElementTypeButton elements found in page source.")
            except Exception as _de:
                logger.warning("Diagnostic dump failed: %s", _de)
            return False

        # ── Wait for install to complete ──────────────────────────────────────
        logger.info("Waiting up to 300s for installation to complete…")
        install_confirmed = False
        deadline = time.time() + 300

        while time.time() < deadline:
            try:
                alert = tf_driver.switch_to.alert
                logger.info("Install-phase alert: %s – accepting", alert.text)
                alert.accept()
                time.sleep(1)
                continue
            except Exception:
                pass

            for open_label in ("Open", "OPEN"):
                open_el = _wait_for_element(
                    tf_driver, AppiumBy.ACCESSIBILITY_ID, open_label, timeout=1
                )
                if open_el:
                    _elapsed = time.monotonic() - _install_t0
                    logger.info(
                        "=== '%s' installed – '%s' button detected (%.0fs) ===",
                        app_name, open_label, _elapsed,
                    )
                    install_confirmed = True
                    break
            if install_confirmed:
                break

            # Confirm via devicectl (catches cases where TestFlight UI doesn't update)
            result = subprocess.run(
                ["xcrun", "devicectl", "device", "info", "apps", "--device", device_udid],
                capture_output=True, text=True,
            )
            if bundle_id in result.stdout:
                _elapsed = time.monotonic() - _install_t0
                logger.info(
                    "=== '%s' installed – confirmed via devicectl (%.0fs) ===",
                    app_name, _elapsed,
                )
                install_confirmed = True
                break

            # Check for error messages on the detail page
            try:
                src = tf_driver.page_source
                for err_word in ("Requires OS Update", "cannot be installed", "Error"):
                    if err_word in src:
                        logger.warning("Install blocked: '%s' found on screen", err_word)
                        return False
            except Exception:
                pass

            time.sleep(2)

        if not install_confirmed:
            logger.warning("Installation not confirmed after 300s.")
        return install_confirmed

    except Exception as exc:
        logger.error("TestFlight install failed: %s", exc, exc_info=True)
        return False
    finally:
        if tf_driver:
            try:
                tf_driver.quit()
            except Exception:
                pass
        time.sleep(2)


def _dismiss_from_developer_if_present(driver, timeout=6):
    """
    Dismiss the TestFlight 'From the Developer' release-notes overlay.

    After a fresh TestFlight install the app shows TWO pages:
      Page 1: 'From the Developer' with a 'Next' button at the bottom.
      Page 2: 'Start Testing' (or 'Begin Testing') button.
    Both must be tapped before any app UI (onboarding) is reachable.

    NOTE: These pages are rendered by the SYSTEM (not the app).
    Appium cannot see their elements; we detect the overlay via the app
    root's ``visible`` attribute and tap by coordinate if needed.
    """
    logger.info("Checking for 'From the Developer' TestFlight overlay…")

    def _app_ui_visible() -> bool:
        for by, loc in (
            (AppiumBy.ACCESSIBILITY_ID, "Get Started"),
            (AppiumBy.ACCESSIBILITY_ID, "Tab Bar"),
        ):
            try:
                els = driver.find_elements(by, loc)
                if els and any(e.is_displayed() for e in els[:2]):
                    return True
            except Exception:
                continue
        return False

    if _app_ui_visible():
        logger.info("App UI already visible – no 'From the Developer' overlay to dismiss")
        return

    def _app_root_visible() -> bool:
        """Return True when the app itself (not just its children) is visible."""
        try:
            import re
            src = driver.page_source
            m = re.search(
                r'<XCUIElementTypeApplication[^>]+visible="(\w+)"', src
            )
            if m:
                val = m.group(1).lower()
                logger.debug("App root visible=%s", val)
                return val == "true"
        except Exception as _e:
            logger.debug("_app_root_visible check failed: %s", _e)
        return True  # fallback: assume visible

    if _app_root_visible():
        logger.info("App root is visible – no 'From the Developer' overlay to dismiss")
        return

    logger.info(
        "App root is NOT visible – TestFlight overlay detected. "
        "The overlay is system-level; Appium CAN still tap app elements "
        "behind it, so we skip dismissal and proceed with the app flow."
    )
    # The overlay will auto-dismiss or remain harmless – the app's
    # buttons (Continue, etc.) are still tappable through it.

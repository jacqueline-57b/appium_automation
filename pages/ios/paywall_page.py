"""
PaywallPage (iOS)
-----------------
Page Object for the AI Cleaner paywall / subscription screens on iOS.

Responsibilities:
  - Detecting whether a paywall is currently shown
  - Draining iOS native system alerts (ATT, photo permission, etc.)
  - Closing the Superwall paywall (up to two sequential layers)

Superwall shows up to two paywalls after onboarding:
  1. First paywall  – "Free Trial Enabled" / "Try Free" CTA
  2. Second paywall – "Claim Offer" (-50% discount)

The close-button position differs between the two:
  - First paywall:  top-RIGHT  (accessibility ID "ic CloseSmall")
  - Second paywall: top-LEFT   (named button after ~10 s delay)
"""
import logging
import time

from appium.webdriver.common.appiumby import AppiumBy

from ios_config import ANIMATION_WAIT
from pages.ios.base_page import BasePage

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Locators  (verified against live app page source, v5.6 build 1893)
# ---------------------------------------------------------------------------
LOCATORS = {
    # ── Paywall / subscription screen ──────────────────────────────────────
    "btn_start_trial": (
        # "Try Free" StaticText inside the CTA button
        AppiumBy.ACCESSIBILITY_ID,
        "Try Free",
    ),
    "btn_close_paywall": (
        # Superwall WebView renders the close button as "ic CloseSmall"
        # (XCUIElementTypeButton).  Works reliably for the first paywall.
        AppiumBy.ACCESSIBILITY_ID,
        "ic CloseSmall",
    ),
    "lbl_paywall_title": (
        # Visible banner text on the first ("Free Trial") paywall screen
        AppiumBy.ACCESSIBILITY_ID,
        "Free Trial Enabled",
    ),
    "lbl_paywall_discount": (
        # Visible text on the second ("Claim Offer") discount paywall screen
        AppiumBy.ACCESSIBILITY_ID,
        "Claim Offer",
    ),

    # ── GDPR consent (checked after paywall dismiss) ─────────────────────
    "btn_consent": (
        AppiumBy.ACCESSIBILITY_ID,
        "Consent",
    ),
}


class PaywallPage(BasePage):
    """Interactions for the Superwall paywall screens on iOS."""

    # ── Presence ──────────────────────────────────────────────────────────────

    def is_paywall_visible(self, timeout=2) -> bool:
        """Return True when any paywall screen is displayed.

        Check order (fastest-to-detect first):
          1. "ic CloseSmall" × button   (universal: every paywall variant)
          2. "Restore purchase" button  (universal: every paywall variant)
          3. "Try Free" CTA button      (most variants)
          4. "Free Trial Enabled" label (first paywall, original variant)
          5. "Claim Offer" label        (discount / second paywall)

        Optimization: First does an instant check (no wait) across all signals.
        Only falls back to waited checks if timeout > 0 and instant check fails.
        """
        checks = [
            LOCATORS["btn_close_paywall"],                          # "ic CloseSmall"
            (AppiumBy.ACCESSIBILITY_ID, "Restore purchase"),
            LOCATORS["btn_start_trial"],                            # "Try Free"
            LOCATORS["lbl_paywall_title"],                          # "Free Trial Enabled"
            LOCATORS["lbl_paywall_discount"],                       # "Claim Offer"
        ]
        # Fast path: instant check with no wait (catches already-rendered paywall)
        for by, loc in checks:
            try:
                els = self.driver.find_elements(by, loc)
                if els and els[0].is_displayed():
                    logger.info("Paywall visible: True (signal: %r)", loc)
                    return True
            except Exception:
                pass

        # If timeout is very short, skip the waited path (already checked instantly)
        if timeout <= 0.5:
            logger.info("Paywall visible: False")
            return False

        # Slow path: waited checks for paywall that hasn't rendered yet
        for by, loc in checks:
            if self.is_visible(by, loc, timeout=timeout):
                logger.info("Paywall visible: True (signal: %r)", loc)
                return True
        logger.info("Paywall visible: False")
        return False

    # ── Actions ───────────────────────────────────────────────────────────────

    def tap_start_trial(self):
        """Tap the 'Start Free Trial' (or equivalent) button on the paywall."""
        by, loc = LOCATORS["btn_start_trial"]
        self.tap(by, loc)
        logger.info("Started free trial from paywall")

    def _drain_native_alerts(self, context: str = "") -> None:
        """Dismiss any pending iOS system alerts (ATT, photo, camera, etc.).

        Tries up to 3 times in case multiple alerts are queued.  Returns as
        soon as no alert is present.  Photo-library alerts are accepted via
        ``mobile: alert`` with the 'Allow Full Access' button so the app gets
        unrestricted photo access.

        Side effect: sets ``self.last_permission_grant_time`` whenever a
        photo-related alert is accepted (used by the analysis timing test).

        Args:
            context: Optional label included in log messages (e.g. "round 1").
        """
        tag = f" [{context}]" if context else ""
        for _attempt in range(3):
            try:
                alert = self.driver.switch_to.alert
                alert_text = (alert.text or "")
                logger.info("Native alert%s (attempt %d): %r", tag, _attempt + 1, alert_text[:120])
                _is_photo_alert = any(
                    kw in alert_text.lower()
                    for kw in ("photo library", "photos", "camera")
                )
                _granted = False
                if _is_photo_alert:
                    for _btn_label in (
                        "Allow Access to All Photos",
                        "Allow Full Access",
                        "Allow",
                    ):
                        try:
                            self.driver.execute_script("mobile: alert", {
                                "action": "accept",
                                "buttonLabel": _btn_label,
                            })
                            logger.info("Tapped '%s' on photo permission via mobile:alert", _btn_label)
                            _granted = True
                            break
                        except Exception:
                            pass
                if not _granted:
                    alert.accept()
                self.last_permission_grant_time = time.monotonic()
                self.pause(1)
            except Exception:
                break  # no alert present

    def _close_one_paywall(self) -> bool:
        """
        Attempt to close the currently-visible paywall layer.

        Superwall shows up to two paywalls in sequence:
          - First paywall  ("Free Trial Enabled") – close "×" at top-RIGHT
          - Second paywall ("Claim Offer" -50%)   – close "×" at top-LEFT (timed, ~10s delay)

        Strategy (fast path first):
          1. Try 'ic CloseSmall' accessibility ID immediately (works for first paywall).
          2. If that fails, detect variant and use positional/coordinate fallbacks.

        Returns True if a tap was attempted, False if no paywall was detected.
        """
        # ── Fast path: tap 'ic CloseSmall' directly (covers first paywall) ────
        by, loc = LOCATORS["btn_close_paywall"]
        try:
            els = self.driver.find_elements(by, loc)
            if els and els[0].is_displayed():
                els[0].click()
                logger.info("Paywall closed via accessibility ID '%s'", loc)
                return True
        except Exception:
            pass

        # ── Slow path: detect variant for second paywall / fallback ───────────
        discount_visible   = self.is_visible(*LOCATORS["lbl_paywall_discount"], timeout=0.5)
        free_trial_visible = self.is_visible(*LOCATORS["lbl_paywall_title"], timeout=0.5)
        trial_btn_visible  = self.is_visible(*LOCATORS["btn_start_trial"], timeout=0.5)

        if not (discount_visible or free_trial_visible or trial_btn_visible):
            return False  # no paywall on screen

        is_second_paywall = discount_visible and not free_trial_visible and not trial_btn_visible

        if is_second_paywall:
            logger.info("Second paywall ('Claim Offer') detected – waiting for close button…")
            self.pause(12)
        else:
            logger.info("First paywall detected – trying alternate close methods")

        close_tapped = False
        win_size = self.driver.get_window_size()
        w, h = win_size["width"], win_size["height"]

        # Retry accessibility ID after waiting (for second paywall)
        if self.is_visible(by, loc, timeout=2):
            try:
                self.tap(by, loc, timeout=2)
                close_tapped = True
                logger.info("Paywall closed via accessibility ID '%s'", loc)
            except Exception:
                pass

        # ── Strategy 2: nameless button matching the expected corner ──────────
        if not close_tapped:
            try:
                all_btns = self.driver.find_elements(
                    AppiumBy.CLASS_NAME, "XCUIElementTypeButton"
                )
                for btn in all_btns:
                    btn_name = (btn.get_attribute("name") or "").strip()
                    if btn_name:
                        continue  # skip named buttons
                    loc_x = btn.location.get("x", 0)
                    loc_y = btn.location.get("y", 0)
                    btn_w = btn.size.get("width", 0)
                    if is_second_paywall:
                        # Top-LEFT: x < 80, y < 200, small
                        match = loc_x < 80 and loc_y < 200 and 0 < btn_w <= 100
                    else:
                        # Top-RIGHT: x > 200, y < 120, small
                        match = loc_x > 200 and loc_y < 120 and 0 < btn_w <= 100
                    if match:
                        logger.info(
                            "Tapping nameless close button at (%d,%d) size=%dx%d",
                            loc_x, loc_y, btn_w, btn.size.get("height", 0),
                        )
                        btn.click()
                        close_tapped = True
                        break
            except Exception as exc:
                logger.warning("Nameless-button strategy failed: %s", exc)

        # ── Strategy 3: proportional coordinate tap ───────────────────────────
        # fallback – coordinate positions verified on iPhone XR (414×896 logical)
        if not close_tapped:
            if is_second_paywall:
                # "Claim Offer" paywall: gray circle × button at top-left
                tap_x = int(w * 0.097)   # ~40  on 414px wide
                tap_y = int(h * 0.123)   # ~110 on 896px tall
            else:
                # "Free Trial" paywall: × button at top-right
                tap_x = int(w * 0.860)   # ~356 on 414px wide
                tap_y = int(h * 0.078)   # ~70  on 896px tall
            logger.info(
                "Coordinate-tapping close button at (%d, %d) (fallback, %s)",
                tap_x, tap_y,
                "top-left/second" if is_second_paywall else "top-right/first",
            )
            try:
                self.driver.execute_script("mobile: tap", {"x": tap_x, "y": tap_y})
                close_tapped = True
            except Exception as exc:
                logger.warning("Coordinate tap failed: %s", exc)

        return close_tapped

    def close_paywall(self, max_rounds: int = 2, drain_gdpr: bool = True,
                      drain_before: bool = True):
        """
        Dismiss all paywall layers and drain any system alerts / GDPR dialogs.

        Superwall shows up to two sequential paywalls:
          1. First paywall  – "Free Trial Enabled" / "Try Free"
          2. Second paywall – "Get premium access with an exclusive discount" / "Claim Offer"

        Args:
            max_rounds:   Maximum number of paywall-close attempts.  Use 1 when
                          only a single paywall is expected (fresh-install flow).
                          Defaults to 2 for the general case.
            drain_gdpr:   When False, skip the post-paywall GDPR consent check.
                          Set to False for fresh-install flows where GDPR never
                          reappears after the paywall.  Defaults to True.
            drain_before: When False, skip the native-alert drain that runs
                          *before* each paywall close attempt.  Set to False when
                          the caller guarantees no system alert is blocking the
                          paywall.  Defaults to True.
        """
        # Wait for the paywall to render before entering the close loop.
        if not self.is_paywall_visible(timeout=8):
            logger.info("close_paywall: no paywall visible within 8s – skipping")
            return

        for paywall_round in range(max_rounds):
            if drain_before:
                self._drain_native_alerts(context=f"before close round {paywall_round + 1}")

            if not self._close_one_paywall():
                logger.info("No more paywalls detected (round %d)", paywall_round + 1)
                break
            self.pause(2)  # wait for paywall dismiss animation

        # Always drain alerts that appear AFTER the last paywall is dismissed
        self._drain_native_alerts(context="post-paywall")

        # Drain any GDPR consent dialogs that reappear on the home screen.
        if drain_gdpr:
            by_consent, loc_consent = LOCATORS["btn_consent"]
            for gdpr_round in range(5):
                if not self.is_visible(by_consent, loc_consent, timeout=1):
                    break
                logger.info("GDPR appeared after paywall close (round %d) – dismissing", gdpr_round + 1)
                self.tap(by_consent, loc_consent)
                self.pause(ANIMATION_WAIT)
        logger.info("Paywall(s) closed")

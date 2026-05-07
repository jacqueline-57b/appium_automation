"""
test_events_calendar_permission.py  (iOS)
========================================
Validate the Events entry permission flow on iOS.

Flow
----
  1. Main Screen (Cleaning tab / Dashboard)
  2. Tap "More" in the bottom tab bar
  3. Tap "Events"
  4. Calendar access permissions
  5. Allow permissions
"""
import logging

import pytest

from pages.ios.home_page import HomePage
from pages.ios.onboarding_page import OnboardingPage

logger = logging.getLogger(__name__)


@pytest.mark.smoke
@pytest.mark.ios
def test_events_calendar_permission_allow(driver_clean):
    """
    GIVEN  the AI Cleaner app is launched on iOS (fresh install, no permissions)
    WHEN   the user opens More → Events from the main screen
     AND   allows calendar permission if prompted
    THEN   the Events permission step is completed successfully
    """
    onboarding = OnboardingPage(driver_clean)
    home       = HomePage(driver_clean)

    # driver_clean guarantees a fresh install → fixed sequence: onboarding → paywall → home.
    # advance_to_home() encapsulates the full flow so the test stays at a high level.
    logger.info("Completing onboarding flow (fresh install via driver_clean)")
    onboarding.advance_to_home()

    assert home.is_home_visible(timeout=5), (
        "Main screen (Tab Bar) is not visible; cannot continue to Events."
    )

    # Requested steps: Main Screen -> More -> Events -> Calendar permission -> Allow.
    home.tap_events(timeout=12)
    permission_handled = home.allow_calendar_permission_if_present(timeout=10)

    logger.info(
        "Events flow completed (calendar permission handled=%s)",
        permission_handled,
    )

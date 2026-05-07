"""
tests/conftest.py  (root-level)
================================
Shared pytest configuration for all platforms (iOS + Android).

Responsibilities
----------------
- Configure root logging so every test run has consistent log output.
- Register custom markers to suppress PytestUnknownMarkWarning.

Platform-specific fixtures and setup live in:
  tests/ios/conftest.py
  tests/android/conftest.py
"""
import logging
import pytest


# ── Logging ───────────────────────────────────────────────────────────────────

def pytest_configure(config):
    """
    Called once before collection.

    Sets up a concise log format for the root logger so that all
    test output (driver setup, page-object calls, assertions) is
    formatted uniformly regardless of which platform is under test.
    """
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
        datefmt="%H:%M:%S",
    )

    # ── Register custom markers ────────────────────────────────────────────────
    config.addinivalue_line(
        "markers",
        "smoke: critical first-launch path — must pass before any release",
    )
    config.addinivalue_line(
        "markers",
        "benchmark: timing / performance measurement — not part of regular CI gate",
    )
    config.addinivalue_line(
        "markers",
        "regression: non-smoke functional tests — run on scheduled cadence",
    )
    config.addinivalue_line(
        "markers",
        "ios: iOS-only test (requires XCUITest / real device or simulator)",
    )
    config.addinivalue_line(
        "markers",
        "android: Android-only test (requires UiAutomator2 / emulator or real device)",
    )
    config.addinivalue_line(
        "markers",
        "both: test that runs on both iOS and Android",
    )

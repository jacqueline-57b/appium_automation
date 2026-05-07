"""
base_config.py
--------------
Shared Appium server address and timeout constants used by BOTH the iOS
and Android configurations.  Import from here instead of duplicating values.
"""

# ── Appium Server ─────────────────────────────────────────────────────────────
APPIUM_HOST = "127.0.0.1"
APPIUM_PORT = 4723
APPIUM_URL  = f"http://{APPIUM_HOST}:{APPIUM_PORT}"

# ── Timeouts (seconds) ────────────────────────────────────────────────────────
DEFAULT_WAIT   = 10
LONG_WAIT      = 20
ANIMATION_WAIT = 3

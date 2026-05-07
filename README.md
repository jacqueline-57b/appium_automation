# AI Cleaner – Appium iOS Automation

End-to-end test automation suite for the **AI Cleaner** iOS app, built with
[Appium](https://appium.io) + [pytest](https://pytest.org) and reporting via
[Allure](https://allurereport.org).

---

## Prerequisites

| Tool | Minimum version | Install |
|------|----------------|---------|
| Python | 3.12 | [python.org](https://www.python.org) |
| Appium Server | 2.x | `npm install -g appium` |
| Appium XCUITest driver | latest | `appium driver install xcuitest` |
| Allure CLI | 2.x | `brew install allure` |
| Xcode | 15+ | Mac App Store |
| WebDriverAgent | pre-built | see [WDA setup](#wda-setup) |

A **real iOS device** (or simulator) running the AI Cleaner app is required.
Tests are developed against an iPhone XR running iOS 18.

---

## Installation

```bash
# 1. Clone the repo
git clone <repo-url>
cd appium_automation

# 2. Create a virtual environment
python3 -m venv .venv && source .venv/bin/activate

# 3. Install Python dependencies
pip install -r requirements.txt
```

---

## Configuration

All device and app settings live in **`ios_config.py`** at the project root.
The most common values to change:

| Setting | Description | Default |
|---------|-------------|---------|
| `DEVICE_UDID` | Real device UDID (override with `DEVICE_UDID` env var) | `00008020-...` |
| `XCODE_ORG_ID` | Apple Developer Team ID (override with `XCODE_ORG_ID` env var) | `9Y5SC9A9CN` |
| `USE_REAL_DEVICE` | `True` = real device, `False` = simulator | `True` |
| `BUNDLE_ID` | App bundle identifier | `ai.cleaner.app` |

### Environment variables

```bash
export DEVICE_UDID=<your-device-udid>
export XCODE_ORG_ID=<your-team-id>

# Optional: reinstall app before tests
export REINSTALL_FROM_TESTFLIGHT=true      # via TestFlight
export REINSTALL_APP_IPA=/path/to/app.ipa  # via local IPA
```

### WDA setup

Pre-build WebDriverAgent once and point `derivedDataPath` in
`REAL_DEVICE_CAPABILITIES` to your DerivedData folder, or export:

```bash
export WDA_DERIVED_DATA_PATH=~/Library/Developer/Xcode/DerivedData/WebDriverAgent-<hash>
```

---

## Running Tests

Start the Appium server first:

```bash
appium --port 4723
```

Then run in a separate terminal:

```bash
# Full smoke suite (fresh install via TestFlight)
python3 -m pytest tests/ios/test_smoke.py -v -s

# Analysis benchmark (timing test)
python3 -m pytest tests/ios/test_analysis_timing.py -v -s

# All iOS tests
python3 -m pytest tests/ios/ -v

# Filter by marker
python3 -m pytest -m smoke          # smoke tests only
python3 -m pytest -m benchmark      # benchmark tests only
```

Allure results are written automatically to `results/allure-results/` on
every run (configured in `pytest.ini`).

---

## Allure Report

```bash
# Generate a static HTML report
allure generate results/allure-results --clean -o results/allure-report
allure open results/allure-report

# Or serve a live report directly (opens browser automatically)
allure serve results/allure-results
```

The report shows:
- Test suite hierarchy (Epic → Feature → Story)
- Per-step pass/fail with timing
- Severity labels (`CRITICAL` for smoke, etc.)
- History trend across runs (when `results/allure-results` is preserved)

---

## Project Structure

```
appium_automation/
├── ios_config.py               # Device caps, bundle ID, env toggles
├── android_config.py           # Android caps (future)
├── base_config.py              # Shared timeouts / Appium URL
├── pytest.ini                  # Pytest options + Allure output dir
├── requirements.txt            # Python dependencies
│
├── pages/ios/
│   ├── base_page.py            # BasePage: wait, tap, navigate_back, swipe
│   ├── home_page.py            # Tab bar, segment tabs, cards, More-tab rows
│   ├── onboarding_page.py      # Onboarding slides → paywall → home
│   └── paywall_page.py         # Paywall detection and dismissal
│
├── utils/
│   ├── ios_device.py           # devicectl helpers: install, version, device info
│   ├── ios_permissions.py      # Grant photo access via Manage Access CTA
│   ├── testflight.py           # Automated TestFlight install flow
│   └── photo_upload.py         # Simulator photo seeding
│
├── tests/ios/
│   ├── conftest.py             # driver / driver_clean fixtures
│   ├── test_smoke.py           # TC-SMOKE-001: full first-launch flow (13 steps)
│   └── test_analysis_timing.py # Benchmark: time-to-analysis-complete
│
└── results/
    ├── allure-results/         # Raw Allure data (auto-generated, gitignored)
    ├── allure-report/          # Rendered HTML report (auto-generated, gitignored)
    └── analysis_benchmark.json # Benchmark run history
```

---

## Test Overview

### `test_smoke.py` — TC-SMOKE-001

Full first-launch flow on a **freshly installed** app (via TestFlight).
Covers 13 steps end-to-end:

| Step | Description |
|------|-------------|
| 1 | Onboarding → Paywall dismiss → Home |
| 2 | Grant photo access (Manage Access CTA) |
| 3 | Segment tabs: Photos / Videos / Contacts |
| 4 | AI Smart Clean button |
| 5 | Photo category cards: Similar · Duplicate · Screenshots |
| 6 | Email tab |
| 7 | Boost tab *(from Email — no home return)* |
| 8 | Compress tab *(from Boost — no home return)* |
| 9 | More → Contacts *(from Compress; grants contacts permission)* |
| 10 | More → Events *(grants calendar permission if prompted)* |
| 11 | More → Secret Space |
| 12 | More → Email Check |
| 13 | Return to Cleaning tab · dismiss any scan modal · final assertion |

### `test_analysis_timing.py`

Measures the time from granting photo access to analysis completion.
Results are appended to `results/analysis_benchmark.json` with device
model, OS version, app build, and elapsed seconds.

---

## Key Design Decisions

- **No `driver.back()` on iOS** — XCUITest maps it to the hardware Home
  button, which backgrounds the app. `BasePage.navigate_back()` uses
  accessibility-ID back buttons, nav-bar XPath, then a left-edge swipe.
- **`driver_clean` fixture** always uninstalls + reinstalls via TestFlight
  to ensure a permission-clean state before the smoke test.
- **Non-fatal category cards** — photo analysis may still be running on
  first launch; `tap_photo_category()` returns `bool` and the test logs a
  warning instead of failing.
- **`dismiss_fullscreen_and_return_home()`** — called once after returning
  to the Cleaning tab; closes any paywall or scan-results modal that may
  have appeared while background analysis completed.

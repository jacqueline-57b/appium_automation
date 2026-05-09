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

### Finding your device UDID

> **Important:** use `xcrun xctrace` or `idevice_id`, **not** `xcrun devicectl`.
> `xcrun devicectl` returns CoreDevice UUIDs that Appium does not accept.

```bash
xcrun xctrace list devices   # lists all real devices + simulators with correct UDIDs
idevice_id -l                # real device only (requires libimobiledevice)
```

### WDA setup

Pre-build WebDriverAgent once and point `derivedDataPath` in
`REAL_DEVICE_CAPABILITIES` to your DerivedData folder, or export:

```bash
export WDA_DERIVED_DATA_PATH=~/Library/Developer/Xcode/DerivedData/WebDriverAgent-<hash>
```

Find your hash with:

```bash
find ~/Library/Developer/Xcode/DerivedData -maxdepth 1 -name "WebDriverAgent-*" -type d
```

---

## Preflight Check

Run the environment check before executing any tests or using the agent pipeline:

```bash
bash workflow/scripts/preflight.sh
```

This validates: Appium server, iOS device connection, WDA bundle, Python
dependencies, script permissions, and agent/doc files. Fix all reported
**errors** before proceeding; **warnings** are non-blocking.

---

## Running Tests

> **Always use `python3 -m pytest`, not bare `pytest`.**
> The system `pytest` binary may point to a different Python version that
> does not have `allure-pytest` installed, causing:
> `error: unrecognized arguments: --alluredir=results/allure-results`

Start the Appium server in a separate terminal:

```bash
appium --port 4723
```

### Quick single-test runner (recommended)

```bash
# Run any single test with clean output + failure screenshot
bash workflow/scripts/test-quick.sh <test_file> [test_function] [platform]

# Examples
bash workflow/scripts/test-quick.sh tests/ios/test_smoke.py
bash workflow/scripts/test-quick.sh tests/ios/test_compress.py test_tc_compress_001_photo_compress_quality_selector ios
bash workflow/scripts/test-quick.sh tests/ios/test_events_calendar_permission.py test_events_calendar_permission_allow ios
bash workflow/scripts/test-quick.sh tests/ios/test_analysis_timing.py
```

### pytest directly

```bash
# All iOS tests
python3 -m pytest tests/ios/ -v

# Specific test file
python3 -m pytest tests/ios/test_compress.py -v -s

# Filter by marker
python3 -m pytest -m smoke        # smoke tests only
python3 -m pytest -m regression   # regression tests only
python3 -m pytest -m benchmark    # benchmark / timing tests only
```

### Lint check (before committing)

```bash
bash workflow/scripts/lint-check.sh pages/ios/<file>.py
bash workflow/scripts/lint-check.sh tests/ios/<file>.py
```

---

## Allure Report

```bash
# Serve a live report (opens browser automatically)
allure serve results/allure-results

# Or generate a static HTML report
allure generate results/allure-results --clean -o results/allure-report
allure open results/allure-report
```

The report shows per-step pass/fail with timing, severity labels, and
history trend across runs.

---

## Agent Workflow (AI-Assisted Test Generation)

This project includes an autonomous AI pipeline for writing and running new
tests from plain-English test steps — no manual locator research required.

### How it works

The pipeline is designed for **GitHub Copilot Agent Mode** in VS Code
(Copilot Chat → Agent tab). Paste test steps in any format (numbered list,
Gherkin, prose) prefixed with the pipeline agent file:

```
#file:workflow/agents/pipeline-agent.md

Test Steps:
1 - Onboarding the AI Cleaner app
2 - Tap on compress card
3 - Allow the photos permission
...

Platform: iOS
Expected Result: User lands on Quality Selector screen
```

The agent then runs autonomously through six steps:

| Step | What happens |
|------|-------------|
| **0 — Intake & Preflight** | Parses input, detects active skills, audits existing code, runs `preflight.sh` |
| **1 — Requirements** | Decomposes test steps into atomic units (skipped if existing code covers ≥ 80%) |
| **2 — Architecture** | Verifies locators via MCP Appium tools, designs Page Object methods |
| **3 — Code Generation** | Writes/extends Page Object files and test files, runs lint + syntax checks |
| **4 — Execution** | Runs the test; auto-fixes locator/timing/permission issues (up to 5 iterations) |
| **5 — Knowledge** | Extracts reusable patterns into `coding-rules.md` and skill files |

### Agents

| File | Role |
|------|------|
| `workflow/agents/pipeline-agent.md` | **Main orchestrator** — invoke this one |
| `workflow/agents/test-analyst.md` | Breaks requirements into testable units |
| `workflow/agents/test-architect.md` | Designs locators and Page Object structure |
| `workflow/agents/test-coder.md` | Generates Page Object and test code |
| `workflow/agents/test-runner.md` | Executes tests and classifies failures |
| `workflow/agents/test-summarizer.md` | Produces session summary and run report |
| `workflow/agents/add-test.md` | Lightweight agent for adding a single test to an existing file |

### Skills (reusable code libraries)

Skills provide verified locators and ready-to-use code snippets for common
flows. The pipeline agent loads them automatically based on keywords in the
test steps.

| File | Triggered by |
|------|-------------|
| `workflow/skills/onboarding-flow.md` | `onboarding`, `first launch`, `Get Started` |
| `workflow/skills/paywall-handling.md` | `paywall`, `subscription`, `free trial` |
| `workflow/skills/permission-handling.md` | `permission`, `photos`, `allow`, `grant access` |
| `workflow/skills/analysis-timing.md` | `timing`, `benchmark`, `elapsed`, `t=0` |

### Artifacts

All pipeline artifacts are saved under `workflow/tmp/` (gitignored):

```
workflow/tmp/
├── tc_<id>_requirement.md   # parsed requirements (Step 1)
├── tc_<id>_design.md        # architecture plan (Step 2)
├── tc_<id>_run_report.md    # execution log with iteration details (Step 4)
└── failures/                # failure screenshots (auto-captured on test fail)
```

---

## Project Structure

```
appium_automation/
├── ios_config.py               # Device caps, bundle ID, env toggles
├── android_config.py           # Android caps
├── base_config.py              # Shared timeouts / Appium URL
├── pytest.ini                  # Pytest options + Allure output dir
├── requirements.txt            # Python dependencies
│
├── pages/ios/
│   ├── base_page.py            # BasePage: wait, tap, navigate_back, swipe
│   ├── home_page.py            # Tab bar, segment tabs, cards, More-tab rows
│   ├── onboarding_page.py      # Onboarding slides → paywall → home
│   ├── paywall_page.py         # Paywall detection and dismissal
│   └── compress_page.py        # Compress feature: card, photo selection, quality selector
│
├── pages/android/
│   ├── base_page.py
│   ├── home_page.py
│   ├── onboarding_page.py
│   └── paywall_page.py
│
├── utils/
│   ├── ios_device.py           # devicectl helpers: install, uninstall, device info
│   ├── ios_permissions.py      # Grant photo access via Manage Access CTA
│   ├── testflight.py           # Automated TestFlight install flow
│   └── photo_upload.py         # Simulator photo seeding
│
├── tests/ios/
│   ├── conftest.py             # driver / driver_clean fixtures
│   ├── test_smoke.py           # TC-SMOKE-001: full first-launch flow
│   ├── test_compress.py        # TC-COMPRESS-001: photo compress → quality selector
│   ├── test_events_calendar_permission.py  # Events calendar permission flow
│   └── test_analysis_timing.py # TC-TIMING-001/002: photo analysis benchmark
│
├── workflow/
│   ├── agents/                 # Copilot Agent Mode orchestrators (see Agent Workflow)
│   ├── skills/                 # Reusable code libraries for common flows
│   ├── scripts/
│   │   ├── preflight.sh        # Environment check (run before pipeline)
│   │   ├── test-quick.sh       # Single-test runner with failure screenshot
│   │   ├── lint-check.sh       # Forbidden-pattern linter
│   │   └── cleanup-artifacts.sh # Remove workflow/tmp artifacts for a case ID
│   ├── docs/
│   │   └── coding-rules.md     # Page Object conventions, locator strategy
│   └── tmp/                    # Pipeline artifacts (gitignored)
│
└── results/
    ├── allure-results/         # Raw Allure data (gitignored)
    ├── allure-report/          # Rendered HTML report (gitignored)
    └── analysis_benchmark.json # Benchmark run history
```

---

## Key Design Decisions

- **No `driver.back()` on iOS** — XCUITest maps it to the hardware Home
  button, which backgrounds the app. `BasePage.navigate_back()` uses
  accessibility-ID back buttons, nav-bar XPath, then a left-edge swipe.
- **`driver_clean` fixture** always uninstalls + reinstalls via TestFlight
  to ensure a permission-clean state before tests that assert on dialogs.
- **Dynamic button labels** — action buttons like "Compress 2 Photos" use
  `contains()` XPath rather than exact-match locators to handle variable counts.
- **`cell.click()` over `mobile: tap`** — since appium-xcuitest-driver ≥ 7.x
  the `mobile: tap` script requires explicit `x,y`; `element.click()` is used
  as the primary tap strategy with a coordinate fallback.

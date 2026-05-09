# Copilot Instructions — AI Cleaner Appium Automation

## Project Context
- Repo: Appium-based mobile automation (iOS + Android)
- Style: Page Object pattern under `pages/{platform}/`, tests under `tests/{platform}/`
- Workflow: artifacts saved under `workflow/tmp/` and reused via `#file:` in Copilot Chat

## Key Patterns
- Prefer stable locators (Accessibility ID / UiSelector resourceId/text) over XPath.
- Avoid hard sleeps; use explicit waits (`wait_for`, `wait_for_clickable`, etc.).
- Handle optional system dialogs and A/B variants with bounded retries and clear fallbacks.

### Two Distinct Analysis Timing Scenarios
<!-- Added: 2026-05-07 from TC-TIMING-002 -->
There are two separate benchmarks with different t=0 definitions — never combine them in one test:

| Scenario | t=0 | Test function | Fixture |
|----------|-----|---------------|---------|
| TC-TIMING-001 | `PaywallPage._drain_native_alerts()` accepts iOS photo permission during "Get Started" | `test_photo_analysis_timing` | `driver_clean` |
| TC-TIMING-002 | `els[0].click()` on "Manage Access" button (after onboarding with denied permission) | `test_manage_access_analysis_timing` | `driver_clean` |

Both tests share `_find_analysis_banner` / `_report_result` / `_save_benchmark_result` /
`_collect_run_metadata` in `tests/ios/test_analysis_timing.py`.

**Actual function signatures** (do NOT add parameters that don't exist):
```python
_report_result(elapsed: float, meta: dict, banner_detected: bool, banner_label: str = "", note: str = "")
_save_benchmark_result(elapsed: float, meta: dict)
_collect_run_metadata(driver) -> dict
```

### Denying iOS Photo Permission for "Manage Access" Flow
<!-- Added: 2026-05-07 from TC-TIMING-002 -->
When a test needs "Manage Access" to appear on the home screen, deny the initial photo permission at "Get Started" using `OnboardingPage.tap_get_started_skip_photo_permission()`. This taps "Get Started", then dismisses the alert via `mobile: alert` with `buttonLabel: "Don't Allow"`, falling back to `alert.dismiss()` for non-English locales. **Do NOT use `alert.accept()` or "Select Photos..." in this flow** — they either grant access outright or require photo-picker UI automation.

### Capturing t=0 for "Manage Access" Inside the Utility
<!-- Added: 2026-05-07 from TC-TIMING-002 -->
`_grant_full_photo_access_via_settings()` in `utils/ios_permissions.py` returns a `(bool, float | None)` tuple. The float is `time.monotonic()` captured **immediately after** `els[0].click()` (before the 2-second Settings-load sleep). Always unpack as `tapped, t_zero = _grant_full_photo_access_via_settings(...)`. Callers that don't need the timestamp unpack as `tapped, _ = ...`.

## Agent Mode — Autonomous Pipeline

When running in **Copilot Agent Mode** (VS Code Copilot Chat → Agent tab), you may be
invoked via `#file:workflow/agents/pipeline-agent.md`. In that case:

- You have permission to run terminal commands, read/write files, and use MCP tools.
- Always run `bash workflow/scripts/preflight.sh --json` first and parse the JSON result.
- Save all artifacts yourself — never ask the user to save chat output to a file.
- Use MCP Appium tools (`mcp__appium__find_element`, `mcp__appium__get_page_source`, etc.)
  to verify locators before writing design.md.
- The runner loop is capped at **5 iterations**. Stop and report if exhausted.
- Only escalate to analyst/architect when failure type is 7 or 8 (see `test-runner.md`).

**MCP tools available (when Appium MCP server is running):**
```
mcp__appium__get_page_source       → dump current UI tree (use targeted XPath, not full dump)
mcp__appium__find_element          → verify a single locator exists
mcp__appium__find_elements         → verify locator uniqueness (count must be 1)
mcp__appium__click_element         → navigate app to target screen
mcp__appium__execute_script        → run mobile: commands (e.g. mobile: scroll)
```

**VS Code Tasks** (Cmd+Shift+P → "Tasks: Run Task"):
- `preflight` — run environment check before pipeline
- `run test: custom` — run any single test with prompts for file/filter/platform
- `lint check` — check a file for forbidden patterns
- `allure: serve report` — open the latest test report

## Environment Notes
- Appium server must be reachable at `http://127.0.0.1:4723/status` before running tests.
- iOS real-device runs may require WebDriverAgent build/signing; see `workflow/scripts/preflight.sh`.
- MCP Appium server config: `.vscode/mcp.json` (not committed — configure locally).
- VS Code tasks: `.vscode/tasks.json` (committed — provides keyboard shortcuts for all common ops).

### iOS Device UDID — Use `xcrun xctrace`, NOT `xcrun devicectl`
<!-- Added: 2026-05-08 from TC-COMPRESS-001 -->
`xcrun devicectl list devices` returns **CoreDevice UUIDs** (e.g. `4B374C7D-07FA-...`).
Appium XCUITest driver requires the **traditional 40-char hex UDID** (e.g. `00008020-001248E6267A002E`).
Always retrieve the UDID via:
```bash
xcrun xctrace list devices        # shows Appium-compatible UDIDs
# or
idevice_id -l                     # real device only
```
Set the result in `ios_config.py` → `DEVICE_UDID`, or export `DEVICE_UDID=<udid>` before running.


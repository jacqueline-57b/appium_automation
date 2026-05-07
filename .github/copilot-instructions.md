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

| Scenario | t=0 | Test function | `timing_mode` in JSON |
|----------|-----|---------------|-----------------------|
| TC-TIMING-001 | `alert.accept()` for iOS photo permission during "Get Started" | `test_photo_analysis_timing` | `"onboarding_permission"` |
| TC-TIMING-002 | `els[0].click()` on "Manage Access" button (after onboarding with denied permission) | `test_manage_access_analysis_timing` | `"manage_access"` |

Both use the `driver_analysis` fixture and share `_find_analysis_banner` / `_report_result` / `_save_benchmark_result` in `tests/ios/test_analysis_timing.py`.

### Denying iOS Photo Permission for "Manage Access" Flow
<!-- Added: 2026-05-07 from TC-TIMING-002 -->
When a test needs "Manage Access" to appear on the home screen, deny the initial photo permission at "Get Started" using `OnboardingPage.tap_get_started_skip_photo_permission()`. This taps "Get Started", then dismisses the alert via `mobile: alert` with `buttonLabel: "Don't Allow"`, falling back to `alert.dismiss()` for non-English locales. **Do NOT use `alert.accept()` or "Select Photos..." in this flow** — they either grant access outright or require photo-picker UI automation.

### Capturing t=0 for "Manage Access" Inside the Utility
<!-- Added: 2026-05-07 from TC-TIMING-002 -->
`_grant_full_photo_access_via_settings()` in `utils/ios_permissions.py` returns a `(bool, float | None)` tuple. The float is `time.monotonic()` captured **immediately after** `els[0].click()` (before the 2-second Settings-load sleep). Always unpack as `tapped, t_zero = _grant_full_photo_access_via_settings(...)`. Callers that don't need the timestamp unpack as `tapped, _ = ...`.

### Results JSON — `timing_mode` Field
<!-- Added: 2026-05-07 from TC-TIMING-002 -->
`results/analysis_benchmark.json` entries now include a `"timing_mode"` field (`"onboarding_permission"` or `"manage_access"`) so TC-TIMING-001 and TC-TIMING-002 results are distinguishable when aggregated. Pass `timing_mode=` explicitly to `_report_result()` and `_save_benchmark_result()`.

## Environment Notes
- Appium server must be reachable at `http://127.0.0.1:4723/status` before running tests.
- iOS real-device runs may require WebDriverAgent build/signing; see `workflow/scripts/preflight.sh`.


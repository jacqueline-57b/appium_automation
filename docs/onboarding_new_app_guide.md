# Onboarding a New App to Appium Automation Framework

> A practical guide covering steps, timeline, scope, and known issues  
> for adding a new iOS app to the existing test automation framework.

---

## 1 · Framework Reusability

The framework is split into **generic infrastructure** (reuse as-is) and **app-specific modules** (rewrite per app).

**Reusable — no changes needed**

| Module | Purpose |
|:-------|:--------|
| `base_config.py` | Appium server URL, timeout constants |
| `pages/ios/base_page.py` | Page Object base — wait, tap, swipe, navigate back |
| `utils/ios_device.py` | `xcrun devicectl` wrappers — install, uninstall, query |
| `utils/testflight.py` | TestFlight install/update automation (parameterized) |
| `utils/photo_upload.py` | Seed test media to simulator or Android |
| `pytest.ini` | Marker definitions — smoke, benchmark, ios |
| `workflow/` | AI agent pipeline for test generation |

**Must rewrite for each new app**

| Module | Purpose | Est. Effort |
|:-------|:--------|:------------|
| `ios_config.py` | Bundle ID, device caps, feature flags | 0.5 day |
| `pages/ios/*_page.py` | Screen locators and interactions | 1–2 days per page |
| `utils/ios_permissions.py` | Permission CTA locators | 0.5 day |
| `conftest.py` (partial) | Onboarding reset keys, app-specific fixtures | 0.5 day |
| `tests/ios/test_*.py` | All test cases | Varies |

---

## 2 · Setup Steps

### Step 1 — Prerequisites

| Item | Detail |
|:-----|:-------|
| App access | TestFlight invite or `.ipa` file |
| Bundle ID | e.g. `com.company.appname` |
| Test account | Login credentials (if auth required) |
| Test environment | Staging API endpoints (if backend-dependent) |
| Client test cases | Documented scenarios to automate |
| Device | Real device (USB + trusted) or Simulator |
| Appium server | Running on port 4723 |
| WDA | Pre-built and trusted on real device |

### Step 2 — Configuration `(0.5 day)`

Update `ios_config.py` with new bundle ID, app name, device capabilities, and signing info.

### Step 3 — App Exploration `(1–2 days)`

Install app → walk through all flows manually → capture `page_source` XML per screen using Appium Inspector → record accessibility IDs, XPaths, and screenshots → document permission alert sequence and first-launch flow.

**Output →** `docs/pages_inventory.md`

### Step 4 — Page Objects `(2–4 days)`

Create page classes extending `BasePage` under `pages/ios/`. Each class defines locator constants and action methods for one screen.

### Step 5 — Fixtures `(0.5–1 day)`

Update `conftest.py` — onboarding reset keys, TestFlight app name, and any app-specific session setup.

### Step 6 — Write Tests `(varies)`

Follow existing patterns: `driver_clean` for fresh-install tests, `driver` for shared-session tests. Apply markers (`smoke`, `p0`, `p1`).

### Step 7 — Stabilize `(1–2 days)`

Run full suite on real device → fix flaky waits → add auto-screenshot on failure → verify HTML report output.

---

## 3 · Timeline Estimates

**Minimal — smoke test only**

| Task | Days |
|:-----|-----:|
| Prerequisites + config | 0.5 |
| App exploration + elements | 1–2 |
| Core page objects (home + onboarding) | 1–2 |
| Conftest + fixtures | 0.5 |
| First smoke test | 0.5–1 |
| **Total** | **3.5–6** |

**Full — P0 + P1 coverage**

| Task | Days |
|:-----|-----:|
| Prerequisites + config | 0.5 |
| App exploration + elements | 1–2 |
| Page objects (5–8 pages) | 3–5 |
| Conftest + fixtures | 0.5–1 |
| P0 tests (5–8 cases) | 2–3 |
| P1 tests (8–12 cases) | 3–5 |
| Stability + reporting | 1–2 |
| Documentation | 1 |
| **Total** | **12–19 (~3–4 weeks)** |

---

## 4 · Scope

**Works well out of the box**

- First-launch and onboarding flows
- Permission dialogs (photos, calendar, notifications, ATT)
- Screen navigation and tab switching
- Form input and validation
- Performance benchmarks (timing operations)
- TestFlight install/update lifecycle
- App install/uninstall/reset

**Requires extra effort**

| Scenario | Challenge |
|:---------|:----------|
| WebView / hybrid screens | Context switching (`NATIVE_APP` ↔ `WEBVIEW`) |
| Push notifications | Need server-side API hook or mock |
| Biometric auth | Simulator only — real device cannot simulate |
| Camera / AR | Appium cannot inject camera feed on real device |
| Complex gestures | Possible but fragile — use `mobile: pinch` / W3C Actions |

**Cannot automate**

- System-level overlays (TestFlight "From Developer" trust page)
- Apple Pay sheets
- System Settings toggles (Wi-Fi, Bluetooth)
- App Store rating prompts (`SKStoreReviewController`)

---

## 5 · Common Issues

### Session creation fails

| Cause | Fix |
|:------|:----|
| Appium not running | `curl http://127.0.0.1:4723/status` |
| WDA not trusted | Settings → General → VPN & Device Management |
| WDA signing expired | Rebuild WDA with fresh provisioning |
| Wrong UDID | `xcrun devicectl list devices` |
| Bundle ID mismatch | `xcrun devicectl device info apps --device <udid>` |

### Elements not found

| Cause | Fix |
|:------|:----|
| Stale locator | Capture fresh `page_source` XML |
| Element not loaded | Increase wait or switch to polling |
| Blocked by alert | Dismiss alert first |
| Wrong context | Check `driver.contexts` — switch if needed |

### Permission alerts not handled

Use `mobile: alert` API for precise control:
```python
buttons = driver.execute_script('mobile: alert', {'action': 'getButtons'})
driver.execute_script('mobile: alert', {'action': 'accept', 'buttonLabel': 'Allow'})
```
Alert order matters — some must be accepted, others dismissed.

### TestFlight install timeout

- Slow network → increase timeout (default 300s)
- Shows "OPEN" instead of "INSTALL" → uninstall app first, navigate back, re-enter
- Not signed in → manual Apple ID sign-in required once

### Test flakiness

- Use `find_elements` (returns `[]`) instead of `find_element` (throws)
- Use polling loops (0.2–0.3s sleep) instead of `WebDriverWait`
- Add animation pauses after navigation transitions
- Use `driver_clean` fixture for full test isolation

### Paywall blocks test flow

- Detect paywall presence → multi-strategy close (accessibility ID → unnamed button → coordinate tap)
- Request test account with subscription bypass from client

---

## 6 · Deliverables

| Category | Items |
|:---------|:------|
| **Config** | `ios_config.py`, `requirements.txt`, `README.md` |
| **Pages** | App-specific page objects + element locator dictionary |
| **Tests** | Smoke test, P0 tests, P1 tests, test-case mapping table |
| **Infra** | Updated `conftest.py`, markers, auto-screenshot, HTML reports |
| **Docs** | Test case analysis, known issues, contributor guide |

---

## 7 · Quick Reference

```bash
# Activate environment
cd /Users/57block/Work/ai_cleaner/appium_automation && source .venv/bin/activate

# Check Appium
curl -s http://127.0.0.1:4723/status | python -m json.tool

# Check device
xcrun devicectl list devices

# Run tests
python -m pytest tests/ios/ -m smoke -v -s
python -m pytest tests/ios/ -m p0 -v -s

# Run with HTML report
python -m pytest tests/ios/ -v -s --html=results/report.html --self-contained-html
```

---

*Generated 2026-05-07 · Based on appium_automation framework*

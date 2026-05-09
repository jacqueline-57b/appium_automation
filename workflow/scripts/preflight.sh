#!/usr/bin/env bash
# =============================================================================
# preflight.sh — AI Cleaner Appium environment pre-flight check
# =============================================================================
# Usage:
#   bash workflow/scripts/preflight.sh           # human-readable report
#   bash workflow/scripts/preflight.sh --json    # machine-readable JSON (for agents)
#
# Exit codes:
#   0  = all checks passed (errors=0)
#   1  = one or more errors found
# =============================================================================

set -euo pipefail

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PROJECT_ROOT="$( cd "$SCRIPT_DIR/../.." && pwd )"
JSON_MODE=false

if [[ "${1:-}" == "--json" ]]; then
  JSON_MODE=true
fi

ERRORS=0
WARNINGS=0
declare -a ERROR_MSGS=()
declare -a WARNING_MSGS=()

# ── Helpers ──────────────────────────────────────────────────────────────────

error() {
  ERRORS=$((ERRORS + 1))
  ERROR_MSGS+=("$1")
  if [[ "$JSON_MODE" == "false" ]]; then
    echo "  [ERROR] $1"
  fi
}

warn() {
  WARNINGS=$((WARNINGS + 1))
  WARNING_MSGS+=("$1")
  if [[ "$JSON_MODE" == "false" ]]; then
    echo "  [WARN]  $1"
  fi
}

ok() {
  if [[ "$JSON_MODE" == "false" ]]; then
    echo "  [OK]    $1"
  fi
}

# ── Check 1: Appium server running on port 4723 ───────────────────────────────

if [[ "$JSON_MODE" == "false" ]]; then echo ""; echo "=== Checking Appium Server ==="; fi

if curl -sf "http://127.0.0.1:4723/status" > /dev/null 2>&1; then
  ok "Appium server is running on port 4723"
else
  error "Appium server is NOT running on port 4723. Start Appium (then verify with: curl http://127.0.0.1:4723/status)"
fi

# ── Check 2: iOS device connected ─────────────────────────────────────────────

if [[ "$JSON_MODE" == "false" ]]; then echo ""; echo "=== Checking iOS Device ==="; fi

IOS_DEVICE_COUNT=0
if command -v xcrun &> /dev/null; then
  # Check real device via devicectl
  if xcrun devicectl list devices 2>/dev/null | grep -q "iPhone\|iPad"; then
    IOS_DEVICE_COUNT=$((IOS_DEVICE_COUNT + 1))
    ok "iOS real device connected"
  fi
  # Check simulator
  if xcrun simctl list devices 2>/dev/null | grep -q "(Booted)"; then
    IOS_DEVICE_COUNT=$((IOS_DEVICE_COUNT + 1))
    ok "iOS simulator is booted"
  fi
fi

if [[ "$IOS_DEVICE_COUNT" -eq 0 ]]; then
  warn "No iOS device or booted simulator detected. iOS tests will fail."
else
  ok "iOS device/simulator available ($IOS_DEVICE_COUNT found)"
fi

# ── Check 3: Android device connected ─────────────────────────────────────────

if [[ "$JSON_MODE" == "false" ]]; then echo ""; echo "=== Checking Android Device ==="; fi

if command -v adb &> /dev/null; then
  ANDROID_DEVICES=$(adb devices 2>/dev/null | grep -v "^List\|^$\|^*" | grep -c "device$" || true)
  if [[ "$ANDROID_DEVICES" -gt 0 ]]; then
    ok "Android device connected ($ANDROID_DEVICES found)"
  else
    warn "No Android device connected. Android tests will fail."
  fi
else
  warn "adb not found in PATH. Android tests may fail."
fi

# ── Check 4: AI Cleaner app installed (iOS real device) ───────────────────────

if [[ "$JSON_MODE" == "false" ]]; then echo ""; echo "=== Checking App Installation ==="; fi

IOS_UDID=$(cd "$PROJECT_ROOT" && python3 -c "from ios_config import REAL_DEVICE_CAPABILITIES; print(REAL_DEVICE_CAPABILITIES.get('udid',''))" 2>/dev/null || echo "")
if [[ -n "$IOS_UDID" ]]; then
  if [[ "$IOS_UDID" == "YOUR_DEVICE_UDID" || "$IOS_UDID" == "YOUR_SIMULATOR_UDID" ]]; then
    warn "iOS device UDID is still a placeholder. Set DEVICE_UDID env var or update ios_config.py."
  elif xcrun devicectl device info apps --device "$IOS_UDID" --bundle-id "ai.cleaner.app" &> /dev/null 2>&1; then
    ok "AI Cleaner (iOS) is installed on device $IOS_UDID"
  else
    warn "AI Cleaner (iOS) may not be installed on device $IOS_UDID"
  fi
else
  warn "Could not read iOS device UDID from ios_config.py"
fi

# ── Check 5: Python dependencies ──────────────────────────────────────────────

if [[ "$JSON_MODE" == "false" ]]; then echo ""; echo "=== Checking Python Dependencies ==="; fi

cd "$PROJECT_ROOT"
if python3 -c "import appium, pytest, selenium" 2>/dev/null; then
  ok "Core Python packages (appium, pytest, selenium) are installed"
else
  error "Missing Python packages. Run: pip install -r requirements.txt"
fi

# ── Check 6: workflow/scripts/*.sh are executable ─────────────────────────────

if [[ "$JSON_MODE" == "false" ]]; then echo ""; echo "=== Checking Script Permissions ==="; fi

SCRIPT_ERRORS=0
for script in "$SCRIPT_DIR"/*.sh; do
  if [[ -x "$script" ]]; then
    ok "$(basename $script) is executable"
  else
    error "$(basename $script) is NOT executable. Run: chmod +x workflow/scripts/*.sh"
    SCRIPT_ERRORS=$((SCRIPT_ERRORS + 1))
  fi
done

# ── Check 7: All 5 agent files (plus add-test) exist ─────────────────────────

if [[ "$JSON_MODE" == "false" ]]; then echo ""; echo "=== Checking Agent Files ==="; fi

AGENTS_DIR="$PROJECT_ROOT/workflow/agents"
REQUIRED_AGENTS=("add-test.md" "pipeline-agent.md" "test-analyst.md" "test-architect.md" "test-coder.md" "test-runner.md" "test-summarizer.md")

for agent in "${REQUIRED_AGENTS[@]}"; do
  if [[ -f "$AGENTS_DIR/$agent" ]]; then
    ok "$agent exists"
  else
    error "Missing agent file: workflow/agents/$agent"
  fi
done

# ── Check 8: workflow/docs/coding-rules.md exists ────────────────────────────

if [[ "$JSON_MODE" == "false" ]]; then echo ""; echo "=== Checking Documentation ==="; fi

if [[ -f "$PROJECT_ROOT/workflow/docs/coding-rules.md" ]]; then
  ok "workflow/docs/coding-rules.md exists"
else
  warn "workflow/docs/coding-rules.md missing — architect agent will use generic rules"
fi

# ── Check 9: .github/copilot-instructions.md ──────────────────────────────────

if [[ -f "$PROJECT_ROOT/.github/copilot-instructions.md" ]]; then
  LINE_COUNT=$(wc -l < "$PROJECT_ROOT/.github/copilot-instructions.md")
  if [[ "$LINE_COUNT" -ge 20 ]]; then
    ok ".github/copilot-instructions.md exists ($LINE_COUNT lines)"
  else
    warn ".github/copilot-instructions.md is very short ($LINE_COUNT lines) — add project context"
  fi
else
  warn ".github/copilot-instructions.md not found — Copilot lacks project context"
fi

# ── Check 10: MCP Appium server config ───────────────────────────────────────

if [[ -f "$PROJECT_ROOT/.vscode/mcp.json" ]]; then
  ok ".vscode/mcp.json exists (MCP Appium configured)"
else
  warn ".vscode/mcp.json not found — architect agent cannot verify locators via MCP"
fi

# ── Check 11: WebDriverAgent (WDA) app bundle built ──────────────────────────

if [[ "$JSON_MODE" == "false" ]]; then echo ""; echo "=== Checking WebDriverAgent Bundle ==="; fi

WDA_DERIVED=$(cd "$PROJECT_ROOT" && python3 -c "from ios_config import REAL_DEVICE_CAPABILITIES; print(REAL_DEVICE_CAPABILITIES.get('derivedDataPath',''))" 2>/dev/null || echo "")
if [[ -n "$WDA_DERIVED" ]]; then
  WDA_BUNDLE="$WDA_DERIVED/Build/Products/Debug-iphoneos/WebDriverAgentRunner-Runner.app"
  if [[ -d "$WDA_BUNDLE" ]]; then
    ok "WDA bundle found: $WDA_BUNDLE"
  else
    error "WDA bundle NOT found at: $WDA_BUNDLE
       Fix: cd \$(xcrun xcode-select -p)/../.. && find ~/Library/Developer/Xcode/DerivedData -name 'appium-xcuitest-driver' -type d | head -1 | xargs -I{} bash -c 'cd {}/.. && xcodebuild build-for-testing -project WebDriverAgent.xcodeproj -scheme WebDriverAgentRunner -destination generic/platform=iOS CODE_SIGN_STYLE=Automatic'
       Or simpler: restart Appium and let it rebuild WDA automatically (remove usePrebuiltWDA from config)."
  fi
else
  warn "Could not read derivedDataPath from config.py — skipping WDA bundle check"
fi

# ── Output ────────────────────────────────────────────────────────────────────

if [[ "$JSON_MODE" == "true" ]]; then
  # Build JSON arrays
  ERROR_JSON="["
  for ((i=0; i<${#ERROR_MSGS[@]}; i++)); do
    [[ $i -gt 0 ]] && ERROR_JSON+=","
    ERROR_JSON+="\"${ERROR_MSGS[$i]//\"/\\\"}\""
  done
  ERROR_JSON+="]"

  WARNING_JSON="["
  for ((i=0; i<${#WARNING_MSGS[@]}; i++)); do
    [[ $i -gt 0 ]] && WARNING_JSON+=","
    WARNING_JSON+="\"${WARNING_MSGS[$i]//\"/\\\"}\""
  done
  WARNING_JSON+="]"

  echo "{\"errors\": $ERRORS, \"warnings\": $WARNINGS, \"error_messages\": $ERROR_JSON, \"warning_messages\": $WARNING_JSON}"
else
  echo ""
  echo "============================================"
  echo "  Preflight Result: $ERRORS error(s), $WARNINGS warning(s)"
  echo "============================================"
  if [[ "$ERRORS" -gt 0 ]]; then
    echo ""
    echo "ERRORS (must fix before running agent pipeline):"
    for msg in "${ERROR_MSGS[@]}"; do
      echo "  ✗ $msg"
    done
  fi
  if [[ "$WARNINGS" -gt 0 ]]; then
    echo ""
    echo "WARNINGS (degraded quality if not fixed):"
    for msg in "${WARNING_MSGS[@]}"; do
      echo "  ! $msg"
    done
  fi
  if [[ "$ERRORS" -eq 0 ]]; then
    echo ""
    echo "✅ Ready to run the agent pipeline."
  else
    echo ""
    echo "❌ Fix errors above before starting."
  fi
fi

exit $([[ "$ERRORS" -gt 0 ]] && echo 1 || echo 0)

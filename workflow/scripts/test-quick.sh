#!/usr/bin/env bash
# =============================================================================
# test-quick.sh — Run a single test quickly (skip heavy setup)
# =============================================================================
# Usage:
#   bash workflow/scripts/test-quick.sh <test_file> [test_name_filter] [platform]
#
# Examples:
#   bash workflow/scripts/test-quick.sh tests/ios/test_smoke.py
#   bash workflow/scripts/test-quick.sh tests/ios/test_compress.py test_compress_video_entry
#   bash workflow/scripts/test-quick.sh tests/android/test_smoke.py test_smoke_full ios
#
# Environment variables:
#   SKIP_PHOTO_UPLOAD=1   Skip uploading photos (speeds up runner iterations)
#   APPIUM_LOG_LEVEL=warn Reduce Appium log noise
# =============================================================================

set -euo pipefail

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PROJECT_ROOT="$( cd "$SCRIPT_DIR/../.." && pwd )"

TEST_FILE="${1:-}"
TEST_FILTER="${2:-}"
PLATFORM="${3:-}"

# ── Validate arguments ────────────────────────────────────────────────────────

if [[ -z "$TEST_FILE" ]]; then
  echo "Usage: bash workflow/scripts/test-quick.sh <test_file> [test_name_filter] [platform]"
  echo ""
  echo "Examples:"
  echo "  bash workflow/scripts/test-quick.sh tests/ios/test_smoke.py"
  echo "  bash workflow/scripts/test-quick.sh tests/ios/test_compress.py test_compress_video_entry ios"
  exit 1
fi

if [[ ! -f "$PROJECT_ROOT/$TEST_FILE" ]]; then
  echo "ERROR: Test file not found: $PROJECT_ROOT/$TEST_FILE"
  exit 1
fi

# ── Environment setup ─────────────────────────────────────────────────────────

cd "$PROJECT_ROOT"

# Skip photo upload during runner iterations (photos already seeded)
export SKIP_PHOTO_UPLOAD="${SKIP_PHOTO_UPLOAD:-1}"

# Reduce Appium log noise during quick runs
export APPIUM_LOG_LEVEL="${APPIUM_LOG_LEVEL:-warn}"

# ── Detect platform from file path if not specified ───────────────────────────

if [[ -z "$PLATFORM" ]]; then
  if echo "$TEST_FILE" | grep -q "/ios/"; then
    PLATFORM="ios"
  elif echo "$TEST_FILE" | grep -q "/android/"; then
    PLATFORM="android"
  else
    PLATFORM="unknown"
  fi
fi

# ── Build pytest command ──────────────────────────────────────────────────────

PYTEST_ARGS=(
  "$TEST_FILE"
  "-v"
  "--tb=short"
  "--no-header"
  "--capture=no"     # show print() output (useful for timing tests)
)

# Add test name filter if provided
if [[ -n "$TEST_FILTER" ]]; then
  PYTEST_ARGS+=("-k" "$TEST_FILTER")
fi

# Auto-save screenshot on failure
SCREENSHOT_DIR="$PROJECT_ROOT/workflow/tmp/failures"
mkdir -p "$SCREENSHOT_DIR"

# ── Run ───────────────────────────────────────────────────────────────────────

echo ""
echo "=================================================="
echo "  test-quick.sh"
echo "  Platform : $PLATFORM"
echo "  File     : $TEST_FILE"
echo "  Filter   : ${TEST_FILTER:-<all tests in file>}"
echo "  Root     : $PROJECT_ROOT"
echo "=================================================="
echo ""

START_TIME=$(date +%s)

set +e
${PYTHON:-python3} -m pytest "${PYTEST_ARGS[@]}"
EXIT_CODE=$?
set -e

END_TIME=$(date +%s)
ELAPSED=$((END_TIME - START_TIME))

echo ""
echo "=================================================="
if [[ "$EXIT_CODE" -eq 0 ]]; then
  echo "  RESULT : ✅ PASSED  (${ELAPSED}s)"
else
  echo "  RESULT : ❌ FAILED  (${ELAPSED}s)"
  echo ""
  echo "  Failure screenshots (if any): workflow/tmp/failures/"
  echo ""
  echo "  Next step — paste the output above into Copilot Chat:"
  echo "  #file:workflow/agents/test-runner.md @workspace"
fi
echo "=================================================="
echo ""

exit $EXIT_CODE

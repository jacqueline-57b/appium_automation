#!/usr/bin/env bash
# =============================================================================
# lint-check.sh — Check Python files for forbidden patterns
# =============================================================================
# Usage:
#   bash workflow/scripts/lint-check.sh <file_or_directory>
#   bash workflow/scripts/lint-check.sh pages/ios/compress_page.py
#   bash workflow/scripts/lint-check.sh tests/ios/test_compress.py
#   bash workflow/scripts/lint-check.sh pages/ios/   # check whole directory
#
# Exit codes:
#   0 = no forbidden patterns found
#   1 = one or more forbidden patterns found (must fix before handing to runner)
# =============================================================================

set -euo pipefail

TARGET="${1:-}"
if [[ -z "$TARGET" ]]; then
  echo "Usage: bash workflow/scripts/lint-check.sh <file_or_directory>"
  exit 1
fi

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PROJECT_ROOT="$( cd "$SCRIPT_DIR/../.." && pwd )"

# Resolve to absolute path
if [[ ! "$TARGET" = /* ]]; then
  TARGET="$PROJECT_ROOT/$TARGET"
fi

if [[ ! -e "$TARGET" ]]; then
  echo "ERROR: File or directory not found: $TARGET"
  exit 1
fi

# Collect .py files
if [[ -d "$TARGET" ]]; then
  mapfile -t PY_FILES < <(find "$TARGET" -name "*.py" -not -path "*/__pycache__/*")
else
  PY_FILES=("$TARGET")
fi

if [[ ${#PY_FILES[@]} -eq 0 ]]; then
  echo "No .py files found in $TARGET"
  exit 0
fi

TOTAL_ERRORS=0
TOTAL_WARNINGS=0

echo ""
echo "=== lint-check.sh ==="
echo "Checking ${#PY_FILES[@]} file(s)..."
echo ""

for FILE in "${PY_FILES[@]}"; do
  FILE_ERRORS=0
  FILE_WARNINGS=0
  BASENAME=$(basename "$FILE")

  # ── Rule 1: Hard sleep > 1 second (ERROR) ──────────────────────────────────
  # Matches: time.sleep(N) or self.pause(N) where N is an integer >= 2,
  # or a float >= 1.1 (e.g. 1.5, 2.0).
  # Uses -E (extended regex) for portable cross-platform matching (macOS + Linux).
  MATCHES=$(grep -nE "(time\.sleep|self\.pause)\(([2-9][0-9]*|[1-9][0-9]+|1\.[1-9][0-9]*)\)" "$FILE" 2>/dev/null || true)
  if [[ -n "$MATCHES" ]]; then
    echo "  [ERROR] $BASENAME — Hard sleep > 1s (use wait_for instead):"
    while IFS= read -r line; do
      echo "    $line"
    done <<< "$MATCHES"
    FILE_ERRORS=$((FILE_ERRORS + 1))
  fi

  # ── Rule 2: is_visible() as action gate (ERROR) ────────────────────────────
  # Matches: if self.is_visible(...) — action gated on visibility (should assert instead).
  # Excludes: assert lines, comments, and "if not is_visible(...)" assertion patterns.
  MATCHES=$(grep -n "if.*is_visible(" "$FILE" 2>/dev/null | grep -v "assert\|#\|if not" || true)
  if [[ -n "$MATCHES" ]]; then
    echo "  [ERROR] $BASENAME — is_visible() used as action gate (remove the if-guard):"
    while IFS= read -r line; do
      echo "    $line"
    done <<< "$MATCHES"
    FILE_ERRORS=$((FILE_ERRORS + 1))
  fi

  # ── Rule 3: Silent exception catch (ERROR) ─────────────────────────────────
  # Flags: bare except, except Exception, or any mix that includes a broad type.
  # Filters out lines where ALL caught exception types are from the safe list.
  # Safe list: TimeoutException, NoSuchElementException, NoAlertPresentException,
  #            StaleElementReferenceException, WebDriverException.
  #
  # Two-step filter:
  #   Step A — remove lines where a single whitelisted exception is used alone.
  #   Step B — remove lines where ONLY whitelisted exceptions appear in a tuple.
  # Any line that also contains bare "Exception" or "BaseException" remains flagged.
  MATCHES=$(grep -nE "except[^:]*:$" "$FILE" 2>/dev/null \
    | grep -vE "except\s+(TimeoutException|NoSuchElementException|NoAlertPresentException|StaleElementReferenceException|WebDriverException)(\s+as\s+\w+)?\s*:" \
    | grep -vE "except\s*\(\s*(TimeoutException|NoSuchElementException|NoAlertPresentException|StaleElementReferenceException|WebDriverException)(\s*,\s*(TimeoutException|NoSuchElementException|NoAlertPresentException|StaleElementReferenceException|WebDriverException))*\s*\)(\s+as\s+\w+)?\s*:" \
    || true)
  if [[ -n "$MATCHES" ]]; then
    echo "  [ERROR] $BASENAME — Overly broad bare except (handle specific exceptions):"
    while IFS= read -r line; do
      echo "    $line"
    done <<< "$MATCHES"
    FILE_ERRORS=$((FILE_ERRORS + 1))
  fi

  # ── Rule 4: Direct driver.find_element in test body (WARNING) ─────────────
  # Matches driver usage in test_ files (not in page objects or conftest)
  if echo "$BASENAME" | grep -q "^test_"; then
    MATCHES=$(grep -n "driver\.find_element\b\|driver\.find_elements\b" "$FILE" 2>/dev/null || true)
    if [[ -n "$MATCHES" ]]; then
      echo "  [WARN]  $BASENAME — Direct driver.find_element in test body (use Page Object):"
      while IFS= read -r line; do
        echo "    $line"
      done <<< "$MATCHES"
      FILE_WARNINGS=$((FILE_WARNINGS + 1))
    fi
  fi

  # ── Rule 5: Coordinate tap without fallback comment (WARNING) ──────────────
  MATCHES=$(grep -n "tap_by_percent\|execute_script.*tap" "$FILE" 2>/dev/null | grep -v "# fallback\|# coordinate\|# Fallback\|# FALLBACK" || true)
  if [[ -n "$MATCHES" ]]; then
    echo "  [WARN]  $BASENAME — Coordinate tap without '# fallback' comment:"
    while IFS= read -r line; do
      echo "    $line"
    done <<< "$MATCHES"
    FILE_WARNINGS=$((FILE_WARNINGS + 1))
  fi

  # ── Rule 6: Missing @pytest.mark in test functions (WARNING) ───────────────
  if echo "$BASENAME" | grep -q "^test_"; then
    # Count def test_ functions
    TEST_FUNC_COUNT=$(grep -c "^def test_" "$FILE" 2>/dev/null || true)
    MARK_COUNT=$(grep -c "@pytest\.mark\." "$FILE" 2>/dev/null || true)
    if [[ "$TEST_FUNC_COUNT" -gt 0 && "$MARK_COUNT" -eq 0 ]]; then
      echo "  [WARN]  $BASENAME — No @pytest.mark.xxx found ($TEST_FUNC_COUNT test functions)"
      FILE_WARNINGS=$((FILE_WARNINGS + 1))
    fi
  fi

  # ── Rule 7: assert page_source (ERROR) ────────────────────────────────────
  MATCHES=$(grep -n "assert.*page_source\|page_source.*in " "$FILE" 2>/dev/null | grep -v "#" || true)
  if [[ -n "$MATCHES" ]]; then
    echo "  [ERROR] $BASENAME — page_source string assertion (use is_visible instead):"
    while IFS= read -r line; do
      echo "    $line"
    done <<< "$MATCHES"
    FILE_ERRORS=$((FILE_ERRORS + 1))
  fi

  # ── Summary for this file ──────────────────────────────────────────────────
  if [[ "$FILE_ERRORS" -eq 0 && "$FILE_WARNINGS" -eq 0 ]]; then
    echo "  [OK]    $BASENAME"
  fi

  TOTAL_ERRORS=$((TOTAL_ERRORS + FILE_ERRORS))
  TOTAL_WARNINGS=$((TOTAL_WARNINGS + FILE_WARNINGS))
done

echo ""
echo "======================================"
echo "  lint-check result: $TOTAL_ERRORS error(s), $TOTAL_WARNINGS warning(s)"
echo "======================================"
echo ""

if [[ "$TOTAL_ERRORS" -gt 0 ]]; then
  echo "❌ Fix errors before passing to test-runner."
  exit 1
else
  echo "✅ No blocking errors found."
  exit 0
fi

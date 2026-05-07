#!/usr/bin/env bash
# =============================================================================
# cleanup-artifacts.sh — Clean up workflow/tmp/ artifact files from agent pipeline
# =============================================================================
# Usage:
#   bash workflow/scripts/cleanup-artifacts.sh              # clean ALL artifacts
#   bash workflow/scripts/cleanup-artifacts.sh TC-001       # clean case TC-001 only
#   bash workflow/scripts/cleanup-artifacts.sh SMOKE-003    # clean case SMOKE-003 only
#
# Files cleaned:
#   workflow/tmp/tc_{case_id}_requirement.md
#   workflow/tmp/tc_{case_id}_design.md
#   workflow/tmp/tc_{case_id}_run_report.md
#   workflow/tmp/failures/*.png (failure screenshots)
# =============================================================================

set -euo pipefail

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PROJECT_ROOT="$( cd "$SCRIPT_DIR/../.." && pwd )"
TMP_DIR="$PROJECT_ROOT/workflow/tmp"

CASE_ID="${1:-}"

if [[ -n "$CASE_ID" ]]; then
  # Normalize: TC-001 → tc_001, SMOKE-003 → smoke_003
  NORMALIZED=$(echo "$CASE_ID" | tr '[:upper:]' '[:lower:]' | tr '-' '_')

  echo "Cleaning artifacts for case: $CASE_ID (normalized: $NORMALIZED)"

  COUNT=0
  for f in "$TMP_DIR"/tc_${NORMALIZED}_*.md; do
    if [[ -f "$f" ]]; then
      rm "$f"
      echo "  Removed: $(basename $f)"
      COUNT=$((COUNT + 1))
    fi
  done

  if [[ "$COUNT" -eq 0 ]]; then
    echo "  No artifacts found for case $CASE_ID"
  else
    echo "  Cleaned $COUNT artifact(s)"
  fi
else
  echo "Cleaning all artifacts in workflow/tmp/..."

  COUNT=0
  # Clean .md artifacts (but keep .gitkeep)
  for f in "$TMP_DIR"/*.md; do
    if [[ -f "$f" ]]; then
      rm "$f"
      echo "  Removed: $(basename $f)"
      COUNT=$((COUNT + 1))
    fi
  done

  # Clean failure screenshots
  FAILURES_DIR="$TMP_DIR/failures"
  if [[ -d "$FAILURES_DIR" ]]; then
    SCREENSHOT_COUNT=$(find "$FAILURES_DIR" -name "*.png" 2>/dev/null | wc -l | tr -d ' ')
    if [[ "$SCREENSHOT_COUNT" -gt 0 ]]; then
      find "$FAILURES_DIR" -name "*.png" -delete
      echo "  Removed: $SCREENSHOT_COUNT failure screenshot(s)"
      COUNT=$((COUNT + SCREENSHOT_COUNT))
    fi
  fi

  if [[ "$COUNT" -eq 0 ]]; then
    echo "  Nothing to clean."
  else
    echo "  Total cleaned: $COUNT file(s)"
  fi
fi

echo "Done."

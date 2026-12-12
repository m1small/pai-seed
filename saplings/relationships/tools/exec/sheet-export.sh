#!/usr/bin/env bash
# sheet-export.sh -- Export a Google Sheet tab to CSV
#
# Usage: sheet-export.sh <sheet_id> <tab> <output_path>
#
# Exports all values from the specified Sheet tab via the Sheets API (curl)
# and writes them as a properly escaped CSV file using Python's csv module.
#
# Features:
#   - Auto-refreshes the OAuth token on 401
#   - Rate limit backoff on 429
#   - Proper CSV escaping (double-quoted fields, embedded commas/newlines)
#   - Pads short rows to header width for consistent column count
#   - Reports row count on success
#   - Exits non-zero on failure
#
# Requires: OAuth credentials (default <tree root>/secrets/google-workspace-api.json,
#           or the file named by PAI_CREDENTIALS_FILE)
#           tools/exec/refresh_google_token.sh (token refresh utility)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
source "${SCRIPT_DIR}/../lib/gws_auth.sh"

if [ $# -lt 3 ]; then
  echo "Usage: sheet-export.sh <sheet_id> <tab> <output_path>" >&2
  exit 1
fi

SHEET_ID="$1"
TAB="$2"
OUTPUT_PATH="$3"

# URL-encode the tab name (handles spaces and quotes)
ENCODED_TAB=$(python3 -c "import sys, urllib.parse; print(urllib.parse.quote(sys.argv[1]))" "$TAB")

TMPJSON=$(mktemp)
trap 'rm -f "$TMPJSON"' EXIT

do_read() {
  local token
  token=$(get_token) || return 1
  curl -s -o "$TMPJSON" -w "%{http_code}" \
    "https://sheets.googleapis.com/v4/spreadsheets/${SHEET_ID}/values/${ENCODED_TAB}" \
    -H "Authorization: Bearer $token"
}

HTTP_CODE=$(do_read) || exit 1

# Auto-refresh on 401
if [ "$HTTP_CODE" = "401" ]; then
  echo "Token expired, refreshing..." >&2
  refresh_token
  HTTP_CODE=$(do_read) || exit 1
fi

# Rate limit backoff on 429
if [ "$HTTP_CODE" = "429" ]; then
  echo "Rate limited, waiting 5s..." >&2
  sleep 5
  HTTP_CODE=$(do_read) || exit 1
fi

if [ "$HTTP_CODE" != "200" ]; then
  echo "Error: HTTP ${HTTP_CODE}" >&2
  python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print(d.get('error',{}).get('message','Unknown error'))" "$TMPJSON" >&2 || true
  exit 1
fi

# Convert JSON values to CSV using Python csv module for proper escaping
EXPORT_OUTPUT="$OUTPUT_PATH" EXPORT_JSON="$TMPJSON" python3 << 'PYEOF'
import json, csv, sys, os

with open(os.environ['EXPORT_JSON']) as f:
    data = json.load(f)

values = data.get('values', [])
if not values:
    print("Warning: No data found in tab", file=sys.stderr)
    sys.exit(0)

output_path = os.environ['EXPORT_OUTPUT']
max_cols = len(values[0]) if values else 0

with open(output_path, 'w', newline='') as f:
    writer = csv.writer(f, quoting=csv.QUOTE_ALL)
    for row in values:
        padded = row + [''] * (max_cols - len(row))
        writer.writerow(padded)

print(f"OK: {len(values)} rows exported to {output_path}", file=sys.stderr)
PYEOF

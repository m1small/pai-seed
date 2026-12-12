#!/usr/bin/env bash
# sheet-write.sh -- Write values to a Google Sheet tab/range from a JSON payload file
#
# Usage: sheet-write.sh [--formulas] <sheet_id> <tab> <range> <payload_file>
#
# Options:
#   --formulas  Use USER_ENTERED valueInputOption instead of RAW.
#               Required when writing formulas.
#
# The payload file must contain a Google Sheets API values payload:
#   {"range":"Tab!A1:B3","majorDimension":"ROWS","values":[["key","value"],["k1","v1"]]}
#
# Requires: OAuth credentials (default <tree root>/secrets/google-workspace-api.json,
#           or the file named by PAI_CREDENTIALS_FILE)
#           tools/exec/refresh_google_token.sh (token refresh utility)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
source "${SCRIPT_DIR}/../lib/gws_auth.sh"

# Parse optional --formulas flag
VALUE_INPUT_OPTION="RAW"
if [ "${1:-}" = "--formulas" ]; then
  VALUE_INPUT_OPTION="USER_ENTERED"
  shift
fi

if [ $# -lt 4 ]; then
  echo "Usage: sheet-write.sh [--formulas] <sheet_id> <tab> <range> <payload_file>" >&2
  exit 1
fi

SHEET_ID="$1"
TAB="$2"
RANGE="$3"
PAYLOAD_FILE="$4"

if [ ! -f "$PAYLOAD_FILE" ]; then
  echo "Error: Payload file not found: $PAYLOAD_FILE" >&2
  exit 1
fi

# URL-encode the tab!range
ENCODED_RANGE=$(python3 -c "import sys, urllib.parse; print(urllib.parse.quote(sys.argv[1] + '!' + sys.argv[2], safe=''))" "$TAB" "$RANGE")

RESPONSE_FILE=$(mktemp)
trap 'rm -f "$RESPONSE_FILE"' EXIT

do_write() {
  local token
  token=$(get_token) || return 1
  curl -s -o "$RESPONSE_FILE" -w "%{http_code}" \
    -X PUT "https://sheets.googleapis.com/v4/spreadsheets/${SHEET_ID}/values/${ENCODED_RANGE}?valueInputOption=${VALUE_INPUT_OPTION}" \
    -H "Authorization: Bearer $token" \
    -H "Content-Type: application/json" \
    -d @"$PAYLOAD_FILE"
}

HTTP_CODE=$(do_write) || exit 1

# Auto-refresh on 401
if [ "$HTTP_CODE" = "401" ]; then
  echo "Token expired, refreshing..." >&2
  refresh_token
  HTTP_CODE=$(do_write) || exit 1
fi

# Rate limit backoff on 429
if [ "$HTTP_CODE" = "429" ]; then
  echo "Rate limited, waiting 5s..." >&2
  sleep 5
  HTTP_CODE=$(do_write) || exit 1
fi

if [ "$HTTP_CODE" = "200" ]; then
  CELLS=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1])).get('updatedCells', 0))" "$RESPONSE_FILE")
  echo "OK: ${TAB}!${RANGE} - ${CELLS} cells written"
else
  echo "Error: HTTP ${HTTP_CODE}" >&2
  python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print(d.get('error',{}).get('message','Unknown error'))" "$RESPONSE_FILE" >&2 || true
  exit 1
fi

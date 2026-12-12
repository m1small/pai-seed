#!/usr/bin/env bash
# gws_auth.sh -- Shared authentication for the sapling's Google Workspace tools.
#
# Sourced by the .sh tools that call the Google Sheets/Drive API via curl.
# Provides get_token and refresh_token.
#
# Configuration (environment, optional):
#   PAI_CREDENTIALS_FILE   OAuth credentials JSON.
#                          Default: <tree root>/secrets/google-workspace-api.json
#
# Usage (from a tool script):
#   SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
#   source "${SCRIPT_DIR}/../lib/gws_auth.sh"
#   TOKEN=$(get_token)

PAI_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
CREDENTIALS_FILE="${PAI_CREDENTIALS_FILE:-${PAI_ROOT}/secrets/google-workspace-api.json}"
REFRESH_TOOL="${PAI_ROOT}/tools/exec/refresh_google_token.sh"
export PAI_CREDENTIALS_FILE="$CREDENTIALS_FILE"

# Load the access token from the credentials file.
get_token() {
  if [ ! -f "$CREDENTIALS_FILE" ]; then
    echo "Error: credentials not found at ${CREDENTIALS_FILE}. Provision OAuth credentials there (plans/plan-google-workspace.md) or set PAI_CREDENTIALS_FILE." >&2
    return 1
  fi
  python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['access_token'])" "$CREDENTIALS_FILE"
}

# Refresh the OAuth token via refresh_google_token.sh.
refresh_token() {
  if [ -f "$REFRESH_TOOL" ]; then
    bash "$REFRESH_TOOL" >/dev/null 2>&1
  else
    echo "Error: Token refresh tool not found: $REFRESH_TOOL" >&2
    return 1
  fi
}

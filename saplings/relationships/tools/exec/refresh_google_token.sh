#!/usr/bin/env bash
# refresh_google_token.sh -- Refreshes the Google Workspace API access token.
#
# Reads client_id, client_secret, and refresh_token from the credentials file.
# POSTs to Google's OAuth token endpoint for a new access_token.
# On success, updates the credentials file in place and validates with a Drive API call.
#
# Usage: bash tools/exec/refresh_google_token.sh
# No arguments. Configuration (environment, optional):
#   PAI_CREDENTIALS_FILE   Default: <tree root>/secrets/google-workspace-api.json

set -euo pipefail

PAI_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
CREDENTIALS_FILE="${PAI_CREDENTIALS_FILE:-${PAI_ROOT}/secrets/google-workspace-api.json}"
export CREDENTIALS_FILE

# --- Preflight checks ---

if [[ ! -f "$CREDENTIALS_FILE" ]]; then
    echo "ERROR: Credentials file not found: $CREDENTIALS_FILE"
    echo "Provision OAuth credentials there (plans/plan-google-workspace.md) or set PAI_CREDENTIALS_FILE."
    exit 1
fi

# Extract required fields using python (jq not guaranteed on this system)
extract_field() {
    python3 -c "
import json, os, sys
with open(os.environ['CREDENTIALS_FILE']) as f:
    d = json.load(f)
val = d.get(sys.argv[1], '')
if not val:
    sys.exit(1)
print(val, end='')
" "$1" 2>/dev/null
}

CLIENT_ID=$(extract_field client_id) || true
CLIENT_SECRET=$(extract_field client_secret) || true
REFRESH_TOKEN=$(extract_field refresh_token) || true

for pair in "client_id:$CLIENT_ID" "client_secret:$CLIENT_SECRET" "refresh_token:$REFRESH_TOKEN"; do
    if [[ -z "${pair#*:}" ]]; then
        echo "ERROR: Missing '${pair%%:*}' in $CREDENTIALS_FILE"
        exit 1
    fi
done

# --- Token refresh ---

echo "Refreshing access token..."

RESPONSE=$(curl -s -X POST https://oauth2.googleapis.com/token \
    -d "client_id=$CLIENT_ID" \
    -d "client_secret=$CLIENT_SECRET" \
    -d "refresh_token=$REFRESH_TOKEN" \
    -d "grant_type=refresh_token")
export RESPONSE

# Check for error in response
ERROR=$(python3 -c "
import json, os, sys
d = json.loads(os.environ['RESPONSE'])
if 'error' in d:
    print(d['error'] + ': ' + d.get('error_description', 'no description'))
    sys.exit(1)
" 2>/dev/null) || true

if [[ -n "$ERROR" ]]; then
    echo "ERROR: Token refresh failed -- $ERROR"
    if [[ "$ERROR" == *"invalid_grant"* ]]; then
        echo "The refresh token may be revoked or expired."
        echo "Re-run the full OAuth flow to obtain new credentials."
    fi
    exit 1
fi

# Write the new token into the credentials file in place. The token never
# appears in an argument list or in output. token_obtained_at lets a reader
# judge expiry without refreshing on every call.
EXPIRES_IN=$(python3 -c "
import json, os, time
resp = json.loads(os.environ['RESPONSE'])
if 'access_token' not in resp:
    raise SystemExit('ERROR: token endpoint returned no access_token')
with open(os.environ['CREDENTIALS_FILE']) as f:
    d = json.load(f)
d['access_token'] = resp['access_token']
d['expires_in'] = resp.get('expires_in', 'unknown')
d['token_obtained_at'] = int(time.time())
with open(os.environ['CREDENTIALS_FILE'], 'w') as f:
    json.dump(d, f, indent=2)
print(d['expires_in'])
")

echo "Access token refreshed successfully."
echo "  Expires in: ${EXPIRES_IN}s"

# --- Validate with Drive API ---

echo "Validating token with Drive API (files.list)..."

NEW_TOKEN=$(python3 -c "
import json, os
print(json.load(open(os.environ['CREDENTIALS_FILE']))['access_token'])")

VALIDATE_RESPONSE=$(curl -s -o /dev/null -w "%{http_code}" \
    "https://www.googleapis.com/drive/v3/files?pageSize=1" \
    -H "Authorization: Bearer $NEW_TOKEN")

if [[ "$VALIDATE_RESPONSE" == "200" ]]; then
    echo "Validation passed. Token is operational."
else
    echo "WARNING: Validation returned HTTP $VALIDATE_RESPONSE."
    echo "Token was saved but may not be fully operational."
    exit 1
fi

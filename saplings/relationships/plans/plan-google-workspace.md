# Plan: Google Workspace Connection

## Summary

Connect the PAI to the Principal's Google Workspace account. Enable relationship data persistence through Google Sheets, communication tracking through Gmail, and scheduling awareness through Google Calendar.

## Rationale

The Relationships bough uses a Google Sheet as its persistent store. Connecting Google Workspace activates the full relationship management layer: Sheet-backed identity store, exchange logging from email and calendar, and cross enrichment from multiple Google sources.

## Changes

### Change 1: Provision OAuth credentials

Create a project in the Google developer console (or use an existing one) under the Principal's Google account:
- Enable Google Sheets API, Gmail API, Google Calendar API, Google Drive API.
- Create OAuth 2.0 credentials (Desktop application type).
- Download the credentials JSON.
- Store in `secrets/google-workspace-api.json` (gitignored).

The PAI can guide the Principal through this step-by-step.

### Change 2: Authorize and store refresh token

Run the OAuth authorization flow:
- Open the consent URL in the Principal's browser.
- Authorize the requested scopes (Sheets read/write, Gmail read, Calendar read, Drive file management).
- Store the refresh token in `secrets/google-workspace-api.json`.
- Test token refresh with `tools/exec/refresh_google_token.sh`.

### Change 3: Create the Relationships Sheet

Create a Google Sheet with 3 tabs:
- **Identities** -- Columns per `schemas/relationship-schema.md` Identity entity.
- **Exchanges** -- Columns per Exchange entity, in schema order (A-E). [Import] column for Name via VLOOKUP follows them, at F.
- **Enrichment** -- Columns per Enrichment Log Entry entity.

Add [Import] formula crosswires:
- Identities: last_exchange_date, last_exchange_channel, last_exchange_context from Exchanges (SORTN formula).
- Exchanges: Name from Identities (VLOOKUP formula).

Record Sheet ID in system configuration.

### Change 4: Connect Gmail (read-only)

Enable Gmail read capability:
- Search messages for exchange signals.
- Extract contact information from email headers and signatures.
- Surface unanswered threads and communication patterns.

Write access (drafting) is trust-gated. Start read-only.

### Change 5: Connect Calendar (read-only)

Enable Calendar read capability:
- Surface upcoming meetings with known contacts.
- Extract attendee information for identity enrichment.
- Detect meeting patterns for exchange logging.

## Dependencies

- `schemas/relationship-schema.md` (defines Sheet structure)
- Principal's Google account credentials

## Trigger

When the Principal is ready to connect their Google account. This plan is not urgent -- the system works without it, just without Sheet persistence.

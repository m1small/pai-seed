# PAI Sapling -- Relationships

A Personal AI sapling with a pre-built Relationships bough. Carries proven patterns for managing the people in your life -- identity tracking, exchange logging, cross enrichment, and Sheet-backed persistence.

## What This Is

A **Personal AI** is a system that operates on behalf of one person -- its Principal. It learns your vocabulary, reflects your priorities, and grows through use. This sapling gives you a head start: a working relationship management layer built from patterns hardened through real operational use.

## Quick Start

### Prerequisites

1. **Claude Code** -- Your AI surface.
   ```
   npm install -g @anthropic-ai/claude-code
   ```
   Or: `brew install claude-code`

2. **Git** -- Version control for your system's artifacts.
   ```
   xcode-select --install   # macOS
   ```

3. **GitHub CLI** (optional, for remote persistence)
   ```
   brew install gh
   gh auth login
   ```

### Plant the Sapling

This sapling lives at `saplings/relationships/` in the seed repository. One command installs it into a fresh seed (it replaces the seed's `CLAUDE.md` with the sapling's and leaves the seed's `tree.md`, `LICENSE` and `.gitignore` as they are):

```bash
git clone https://github.com/m1small/pai-seed your-pai-name && cd your-pai-name && tar -C saplings/relationships --exclude=README.md -cf - . | tar -xf - && claude
```

Claude Code reads `CLAUDE.md` on startup and becomes your Personal AI. Have a conversation. The system grows from there.

To check the installed tools without any credential or network: `python3 tools/exec/sheet-manage.py --selftest`.

### What Happens First

Your first session is a conversation, not a configuration. The system will:

1. Learn what you are working on and who matters in your work.
2. Start a glossary of terms you agree on.
3. Help you accomplish something real.
4. Reflect with you on what worked.

The Relationships bough activates when you do real work with people -- not before.

## What's Included

```
CLAUDE.md                           # Bootstrap -- the AI reads this first
schemas/relationship-schema.md      # Identity, Exchange, Enrichment schemas
system/reg-enrichment-rules.md      # Cross enrichment rules
plans/plan-google-workspace.md      # Google Workspace connection plan
tools/exec/sheet-manage.py          # Export, diff, verify, repair the Sheet; --selftest
tools/exec/sheet-export.sh          # Export a Sheet tab to CSV
tools/exec/sheet-write.sh           # Write one Sheet range from a payload file
tools/exec/refresh_google_token.sh  # Refresh the Google access token
tools/lib/gws_auth.sh               # Token loading shared by the .sh tools
tools/sheet-config.example.json     # Template for the Sheet id config
```

The seed supplies `tree.md`, `LICENSE` and `.gitignore`; the sapling does not duplicate them.

## What's Not Included

- **Your data.** The `data/` directory is gitignored. Your contacts, communications, and relationship intelligence stay on your machine.
- **Your credentials.** The `secrets/` directory is gitignored. Your API keys never leave your control.
- **Your glossary.** You build this through conversation. The system does not prescribe your vocabulary.

## Connecting Google Workspace

The Relationships bough uses a Google Sheet for persistent storage. When you are ready:

1. The system will help you provision OAuth credentials for your Google account.
2. Credentials go in `secrets/google-workspace-api.json` (gitignored, never committed), or in the file `PAI_CREDENTIALS_FILE` names.
3. The Sheet is created in your Google Drive, owned by you. Its id goes in `PAI_SHEET_ID` or `data/relationships/sheet-config.json` (template: `tools/sheet-config.example.json`).

This is optional. The system works without it -- you just lose Sheet-backed persistence until you connect.

## Core Values

- **Data Sovereignty** -- You own your data absolutely.
- **Consent First** -- The system does not act without your authorization.
- **Decentralized Access** -- You control your own keys and surfaces.
- **Net Fiduciary Duty** -- The system acts in your interest.

## Provenance

This sapling's structural patterns were generalized from a mature Personal AI's operational experience. No identity data, relationship data, or private content was carried. Only structural patterns travel.

## License

[MIT](LICENSE)

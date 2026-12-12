#!/usr/bin/env python3
"""sheet-manage.py -- Sheet management for the Relationships bough.

One script for the three tabs of the relationship Sheet: Identities,
Exchanges, Enrichment (schemas/relationship-schema.md).

Usage:
  sheet-manage.py export [--tab TAB]         Export Sheet tab to local CSV
  sheet-manage.py push [--tab TAB]           RETIRED: refuses (the live Sheet is the authority)
  sheet-manage.py diff [--tab TAB]           Show diff between Sheet and local CSV
  sheet-manage.py status                     Show sync status for all tabs
  sheet-manage.py schema [--tab TAB]         Show Sheet columns vs CSV columns
  sheet-manage.py verify [--tab TAB]         Verify [Import] formula correctness
  sheet-manage.py repair [--tab TAB]         Repair drifted/missing [Import] formulas.
                                             Refuses a column whose live header is not
                                             the [Import] column it expects.
  sheet-manage.py export-tab --sheet-id ID --tab TAB --out PATH
                                             Export any Sheet tab to CSV (general-purpose)
  sheet-manage.py --selftest                 Offline checks (also: selftest)

Tabs:
  identities  (default)  Identities tab <-> data/relationships/identities.csv
  exchanges              Exchanges tab  <-> data/relationships/exchanges.csv
  enrichment             Enrichment tab <-> data/relationships/enrichment.csv

[Import] columns: the Identities and Exchanges tabs carry formula-backed
columns that pull data from each other (SORTN / VLOOKUP). They exist on the
Sheet but not in the local CSV. Export skips them.

Configuration (the tool names what is missing):
  Sheet id     PAI_SHEET_ID, or "sheet_id" in data/relationships/sheet-config.json
               (PAI_SHEET_CONFIG names another config file). Template:
               tools/sheet-config.example.json. Optional "tabs" renames the Sheet
               tabs, e.g. {"tabs": {"identities": "People"}}.
  Credentials  PAI_CREDENTIALS_FILE, default <tree root>/secrets/google-workspace-api.json.
               The tool reads the access token and refreshes it on 401; it never
               prints it.

Commands that reach the Sheet need both. --selftest and the pure helpers need neither.
"""

import argparse
import csv
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.parse
from datetime import datetime, timezone

# --- Configuration ---

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CREDENTIALS_FILE = os.environ.get(
    "PAI_CREDENTIALS_FILE", os.path.join(ROOT, "secrets", "google-workspace-api.json"))
REFRESH_TOOL = os.path.join(ROOT, "tools", "exec", "refresh_google_token.sh")
CONFIG_FILE = os.environ.get(
    "PAI_SHEET_CONFIG", os.path.join(ROOT, "data", "relationships", "sheet-config.json"))
DATA_DIR = os.path.join(ROOT, "data", "relationships")


class ConfigError(Exception):
    """A required value is not set. The message names what to set."""


def load_config(env=None, config_path=None):
    """Return {"sheet_id": str, "tabs": {tab_key: sheet_tab_name}}.

    Order: PAI_SHEET_ID, then the config file. Raises ConfigError naming the
    variable and the file when neither supplies a sheet id.
    """
    env = os.environ if env is None else env
    path = config_path or env.get("PAI_SHEET_CONFIG", CONFIG_FILE)
    cfg = {}
    if os.path.exists(path):
        try:
            with open(path) as f:
                cfg = json.load(f)
        except ValueError as e:
            raise ConfigError(f"{path} is not valid JSON ({e}). Fix it or set PAI_SHEET_ID.")
        if not isinstance(cfg, dict):
            raise ConfigError(f"{path} must hold a JSON object with a 'sheet_id' key.")
    sheet_id = env.get("PAI_SHEET_ID") or cfg.get("sheet_id") or ""
    if not sheet_id or not isinstance(sheet_id, str):
        raise ConfigError(
            "no Sheet id. Set PAI_SHEET_ID, or put {\"sheet_id\": \"<id>\"} in "
            f"{path} (template: tools/sheet-config.example.json). "
            "The id is the long token in the Sheet's URL.")
    tabs = dict(DEFAULT_TAB_NAMES)
    tabs.update(cfg.get("tabs", {}) or {})
    return {"sheet_id": sheet_id, "tabs": tabs}


DEFAULT_TAB_NAMES = {"identities": "Identities", "exchanges": "Exchanges", "enrichment": "Enrichment"}

TABS = {
    "identities": {
        "sheet_tab": "Identities",
        "local_csv": os.path.join(DATA_DIR, "identities.csv"),
        "row_id": "person_id",
        "authority": "sheet",
        "import_columns": [
            "last_exchange_date [Import]",
            "last_exchange_channel [Import]",
            "last_exchange_context [Import]",
        ],
    },
    "exchanges": {
        "sheet_tab": "Exchanges",
        "local_csv": os.path.join(DATA_DIR, "exchanges.csv"),
        "row_id": "person_id",
        "authority": "sheet",
        "import_columns": ["Name [Import]"],
    },
    "enrichment": {
        "sheet_tab": "Enrichment",
        "local_csv": os.path.join(DATA_DIR, "enrichment.csv"),
        "row_id": "person_id",
        "authority": "sheet",
        "import_columns": [],
        "write_mode": "append_only",
    },
}

# Formula layout: the expected formula for each [Import] column. Positions follow
# schemas/relationship-schema.md: the 14 Identity fields occupy A-N and the three
# [Import] columns follow at O-Q; the 5 Exchange fields (person_id, date, channel,
# direction, context) occupy A-E and Name [Import] follows at F. The selftest
# checks these positions against the schema. Change a position here only after
# changing the Sheet and the schema, and run `verify` after.
# formula_type: "vlookup" (default) or "sortn" (sort-independent, for most-recent lookups)
FORMULA_LAYOUT = {
    "identities": {
        "last_exchange_date [Import]": {
            "col_letter": "O", "col_index": 15,
            "formula_type": "sortn",
            "source_tab": "Exchanges", "source_field": "date",
            "filter_range": "$B:$B", "sort_col": 1, "result_col": 1,
        },
        "last_exchange_channel [Import]": {
            "col_letter": "P", "col_index": 16,
            "formula_type": "sortn",
            "source_tab": "Exchanges", "source_field": "channel",
            "filter_range": "$B:$C", "sort_col": 1, "result_col": 2,
        },
        "last_exchange_context [Import]": {
            "col_letter": "Q", "col_index": 17,
            "formula_type": "sortn",
            "source_tab": "Exchanges", "source_field": "context",
            "filter_range": "$B:$E", "sort_col": 1, "result_col": 4,
        },
    },
    "exchanges": {
        "Name [Import]": {
            "col_letter": "F", "col_index": 6,
            "source_tab": "Identities", "source_col_index": 2,
            "source_range": "$A:$Q", "source_field": "name",
        },
    },
}


def apply_config(cfg):
    """Apply configured tab names to TABS and FORMULA_LAYOUT. Returns the sheet id."""
    for key, name in cfg["tabs"].items():
        if key in TABS:
            TABS[key]["sheet_tab"] = name
    for layout in FORMULA_LAYOUT.values():
        for spec in layout.values():
            spec["source_tab"] = cfg["tabs"].get(spec["source_tab"].lower(), spec["source_tab"])
    return cfg["sheet_id"]


SHEET_ID = None


def sheet_id():
    """The configured Sheet id, loaded on first use. Exits 2 naming what to set."""
    global SHEET_ID
    if SHEET_ID is None:
        try:
            SHEET_ID = apply_config(load_config())
        except ConfigError as e:
            print(f"CONFIG: {e}", file=sys.stderr)
            sys.exit(2)
    return SHEET_ID


# --- Auth ---

def get_token():
    if not os.path.exists(CREDENTIALS_FILE):
        print(f"CONFIG: credentials not found at {CREDENTIALS_FILE}. Provision OAuth "
              "credentials there (plans/plan-google-workspace.md) or set PAI_CREDENTIALS_FILE.",
              file=sys.stderr)
        sys.exit(2)
    try:
        with open(CREDENTIALS_FILE) as f:
            token = json.load(f)["access_token"]
    except (ValueError, KeyError, TypeError):
        token = None
    if not token:
        print(f"CONFIG: {CREDENTIALS_FILE} is not a credentials file with an access_token. "
              "Provision OAuth credentials there (plans/plan-google-workspace.md) or set "
              "PAI_CREDENTIALS_FILE.", file=sys.stderr)
        sys.exit(2)
    return token


def refresh_token():
    subprocess.run(["bash", REFRESH_TOOL], capture_output=True, check=True,
                   env=dict(os.environ, PAI_CREDENTIALS_FILE=CREDENTIALS_FILE))


def api_call(method, url, data=None, retry=True):
    """Make an authenticated API call via curl, refreshing the token on 401."""
    token = get_token()
    with tempfile.NamedTemporaryFile(delete=False) as tmp:
        out_path = tmp.name
    try:
        cmd = ["curl", "-s", "-o", out_path, "-w", "%{http_code}",
               "-X", method, url, "-H", f"Authorization: Bearer {token}",
               "-H", "Content-Type: application/json"]
        if data:
            cmd.extend(["-d", json.dumps(data)])
        result = subprocess.run(cmd, capture_output=True, text=True)
        http_code = result.stdout.strip()
        with open(out_path) as f:
            body = f.read()
    finally:
        os.unlink(out_path)

    if http_code == "401" and retry:
        print("Token expired, refreshing...", file=sys.stderr)
        refresh_token()
        return api_call(method, url, data, retry=False)
    if http_code == "429" and retry:
        print("Rate limited, waiting 5s...", file=sys.stderr)
        time.sleep(5)
        return api_call(method, url, data, retry=False)
    if http_code not in ("200", "201"):
        print(f"API error {http_code}: {body}", file=sys.stderr)
        sys.exit(1)
    return json.loads(body) if body else {}


# --- Sheet Operations ---

def sheet_read(tab_name):
    """Read all values from a Sheet tab. Returns list of lists."""
    encoded = urllib.parse.quote(TABS[tab_name]["sheet_tab"])
    url = f"https://sheets.googleapis.com/v4/spreadsheets/{sheet_id()}/values/{encoded}"
    return api_call("GET", url).get("values", [])


def sheet_read_formulas(range_str):
    """Read formulas from a Sheet range. Returns list of lists."""
    encoded = urllib.parse.quote(range_str)
    url = (f"https://sheets.googleapis.com/v4/spreadsheets/{sheet_id()}/values/{encoded}"
           "?valueRenderOption=FORMULA")
    return api_call("GET", url).get("values", [])


def csv_read(tab_name):
    """Read local CSV. Returns (fieldnames, rows) where rows are dicts."""
    path = TABS[tab_name]["local_csv"]
    if not os.path.exists(path):
        return [], []
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fields = (reader.fieldnames or [])[:]
        rows = list(reader)
    return fields, rows


def csv_write(tab_name, fields, rows):
    """Write local CSV atomically."""
    path = TABS[tab_name]["local_csv"]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, quoting=csv.QUOTE_ALL)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fields})
    os.replace(tmp, path)


# --- Pure logic (no network, no credential: what --selftest exercises) ---

def authored_rows(values, import_cols):
    """Split Sheet values into (authored_header, rows), dropping [Import] columns.

    Short rows are padded to the header width. Returns ([], []) for no values.
    """
    if not values:
        return [], []
    header = values[0]
    idx = [i for i, h in enumerate(header) if h not in import_cols]
    authored_header = [header[i] for i in idx]
    rows = []
    for row_vals in values[1:]:
        padded = row_vals + [""] * (len(header) - len(row_vals))
        rows.append({authored_header[j]: padded[idx[j]] for j in range(len(idx))})
    return authored_header, rows


def compute_diff(sheet_values, csv_fields, csv_rows, row_id, import_cols):
    """Compare Sheet values with local CSV rows. Returns a dict of findings."""
    sheet_header = sheet_values[0]
    sheet_rows = {}
    for row_vals in sheet_values[1:]:
        padded = row_vals + [""] * (len(sheet_header) - len(row_vals))
        row = dict(zip(sheet_header, padded))
        rid = row.get(row_id, "")
        if rid:
            sheet_rows[rid] = row
    csv_by_id = {r[row_id]: r for r in csv_rows if r.get(row_id, "")}

    authored = [h for h in sheet_header if h not in import_cols]
    sheet_ids, csv_ids = set(sheet_rows), set(csv_by_id)
    common_fields = [f for f in csv_fields if f in sheet_header]
    field_changes = {}
    for rid in sorted(sheet_ids & csv_ids):
        for f in common_fields:
            if (sheet_rows[rid].get(f, "") or "").strip() != (csv_by_id[rid].get(f, "") or "").strip():
                field_changes[f] = field_changes.get(f, 0) + 1
    return {
        "sheet_rows": len(sheet_rows),
        "csv_rows": len(csv_by_id),
        "schema_equal": authored == csv_fields,
        "sheet_only_cols": [f for f in authored if f not in csv_fields],
        "csv_only_cols": [f for f in csv_fields if f not in authored],
        "csv_only_rows": sorted(csv_ids - sheet_ids),
        "sheet_only_rows": sorted(sheet_ids - csv_ids),
        "field_changes": field_changes,
    }


def expected_formula(layout_entry, row=2):
    """Build the expected formula string for a layout entry and row number."""
    src = layout_entry
    formula_type = src.get("formula_type", "vlookup")
    lookup_key = src.get("lookup_key", "$A")

    if formula_type == "sortn":
        tab = src["source_tab"]
        return (
            f'=IFERROR(INDEX(SORTN(FILTER({tab}!{src["filter_range"]},'
            f'{tab}!$A:$A={lookup_key}{row}),1,0,{src["sort_col"]},FALSE),'
            f'1,{src["result_col"]}),"")'
        )
    return (f'=IFERROR(VLOOKUP({lookup_key}{row},{src["source_tab"]}!{src["source_range"]},'
            f'{src["source_col_index"]},FALSE),"")')


def header_mismatch(sheet_header, col_name, spec):
    """Why an [Import] formula must not be written to this column, or None.

    FORMULA_LAYOUT names a column letter. The Sheet is edited by hand, so the
    letter can come to hold a different column. A formula is only written where
    the live header is the [Import] column it belongs to.
    """
    pos = spec["col_index"] - 1
    live = str(sheet_header[pos]).strip() if pos < len(sheet_header) else ""
    if live == col_name:
        return None
    if not live:
        return f"column {spec['col_letter']} has no header, expected '{col_name}'"
    return f"column {spec['col_letter']} is '{live}', not '{col_name}'"


# --- Commands ---

def get_import_columns(tab_name):
    return TABS[tab_name].get("import_columns", [])


def cmd_export(tab_name):
    """Export Sheet -> local CSV. Skips [Import] columns (formula-backed, sheet-only)."""
    config = TABS[tab_name]
    import_cols = get_import_columns(tab_name)
    values = sheet_read(tab_name)
    print(f"Exporting {config['sheet_tab']} -> {os.path.basename(config['local_csv'])}")
    if not values:
        print("Sheet tab is empty.")
        return
    if import_cols:
        print(f"  Skipping {len(import_cols)} [Import] columns: {import_cols}")
    header, rows = authored_rows(values, import_cols)
    csv_write(tab_name, header, rows)
    print(f"OK: {len(rows)} rows exported to {config['local_csv']}")


def cmd_push(tab_name):
    """Retired. The live Sheet is the authority.

    Push wrote row k of a local CSV onto Sheet row k+1 with no join on
    person_id, so any sort or roster change since the CSV was written
    misaligned every row. A local CSV is a snapshot and is never pushed over
    the Sheet.
    """
    print(f"REFUSED: push is retired. The live Sheet is the authority for '{tab_name}'; "
          "a local CSV is never pushed over it.", file=sys.stderr)
    print("  Field-level writes go through tools/exec/sheet-write.sh "
          "(one range, from a payload file).", file=sys.stderr)
    sys.exit(1)


def cmd_diff(tab_name):
    """Compare Sheet vs local CSV."""
    config = TABS[tab_name]
    sheet_values = sheet_read(tab_name)
    csv_fields, csv_rows = csv_read(tab_name)
    if not sheet_values:
        print("Sheet tab is empty.")
        return
    if not csv_fields:
        print("Local CSV not found.")
        return

    import_cols = get_import_columns(tab_name)
    d = compute_diff(sheet_values, csv_fields, csv_rows, config["row_id"], import_cols)
    if not d["schema_equal"]:
        print("SCHEMA DIFF (authored columns only):")
        if d["sheet_only_cols"]:
            print(f"  Sheet only: {d['sheet_only_cols']}")
        if d["csv_only_cols"]:
            print(f"  CSV only: {d['csv_only_cols']}")
        if not d["sheet_only_cols"] and not d["csv_only_cols"]:
            print("  Column order differs")
        print()
    if import_cols:
        actual = [h for h in sheet_values[0] if h in import_cols]
        print(f"[Import] columns (sheet-only): {actual}\n")

    print(f"Sheet: {d['sheet_rows']} rows")
    print(f"CSV:   {d['csv_rows']} rows")
    if d["csv_only_rows"]:
        print(f"\nCSV has {len(d['csv_only_rows'])} rows not in Sheet")
    if d["sheet_only_rows"]:
        print(f"\nSheet has {len(d['sheet_only_rows'])} rows not in CSV")
    changed = sum(d["field_changes"].values())
    if changed:
        print(f"\n{changed} field-level differences:")
        for f, count in sorted(d["field_changes"].items(), key=lambda x: -x[1]):
            print(f"  {f}: {count} rows differ")
    elif not d["csv_only_rows"] and not d["sheet_only_rows"]:
        print("\nIn sync.")


def cmd_status():
    """Show sync status for all tabs."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    print(f"Sheet: {sheet_id()}")
    print(f"Check: {now}\n")

    for tab_name, config in TABS.items():
        print(f"--- {tab_name} ({config['sheet_tab']}) ---")
        print(f"  Authority: {config['authority']}")
        print(f"  Local: {os.path.basename(config['local_csv'])}")
        sheet_rows = sheet_cols = 0
        try:
            sheet_values = sheet_read(tab_name)
            sheet_rows = len(sheet_values) - 1 if sheet_values else 0
            sheet_cols = len(sheet_values[0]) if sheet_values else 0
            print(f"  Sheet: {sheet_rows} rows, {sheet_cols} columns")
        except SystemExit:
            print("  Sheet: ERROR (see message above)")

        csv_fields, csv_rows = csv_read(tab_name)
        if csv_fields:
            print(f"  CSV:   {len(csv_rows)} rows, {len(csv_fields)} columns")
        else:
            print("  CSV:   not found")

        import_cols = get_import_columns(tab_name)
        authored_cols = sheet_cols - len(import_cols) if import_cols else sheet_cols
        if sheet_rows and csv_fields:
            if import_cols:
                print(f"  [Import]: {len(import_cols)} formula columns (sheet-only)")
            if sheet_rows == len(csv_rows) and authored_cols == len(csv_fields):
                print("  Status: row/col counts match")
            else:
                print(f"  Status: MISMATCH (sheet {sheet_rows}r/{authored_cols}c authored "
                      f"vs csv {len(csv_rows)}r/{len(csv_fields)}c)")
        print()


def cmd_verify(tab_name):
    """Verify [Import] column formulas against expected layout."""
    layout = FORMULA_LAYOUT.get(tab_name, {})
    if not layout:
        print(f"No [Import] columns defined for {tab_name}.")
        return

    tab = TABS[tab_name]["sheet_tab"]
    print(f"Verifying {tab} [Import] formulas...\n")

    sheet_values = sheet_read(tab_name)
    if not sheet_values:
        print("ERROR: Sheet tab is empty.", file=sys.stderr)
        sys.exit(1)
    sheet_header = sheet_values[0]
    data_rows = len(sheet_values) - 1

    source_headers = {}
    results = []
    all_pass = True
    tab_keys = {c["sheet_tab"].lower(): k for k, c in TABS.items()}

    for col_name, spec in layout.items():
        pos_ok = header_mismatch(sheet_header, col_name, spec) is None
        formula_rows = sheet_read_formulas(f"{tab}!{spec['col_letter']}2")
        actual = formula_rows[0][0] if formula_rows and formula_rows[0] else ""
        expected = expected_formula(spec)
        if not actual:
            status = "MISSING"
            all_pass = False
        elif actual == expected:
            status = "PASS"
        else:
            status = "DRIFT"
            all_pass = False

        src_key = tab_keys.get(spec["source_tab"].lower())
        if src_key and src_key not in source_headers:
            src_values = sheet_read(src_key)
            source_headers[src_key] = src_values[0] if src_values else []
        src_header = source_headers.get(src_key, [])
        if spec.get("formula_type") == "sortn":
            src_field_actual = spec["source_field"]
            src_match = src_field_actual in [h.lower().replace(" [import]", "") for h in src_header]
        else:
            src_idx = spec["source_col_index"] - 1
            src_field_actual = src_header[src_idx] if src_idx < len(src_header) else "(out of range)"
            src_match = spec["source_field"] in src_field_actual

        results.append({"col_name": col_name, "col_letter": spec["col_letter"], "status": status,
                        "pos_ok": pos_ok, "src_match": src_match,
                        "src_field_actual": src_field_actual, "expected": expected, "actual": actual})

    for r in results:
        icon = {"PASS": "+", "DRIFT": "!", "MISSING": "X"}[r["status"]]
        print(f"  [{icon}] {r['col_letter']}: {r['col_name']}")
        print(f"      Status: {r['status']}")
        print(f"      Position: {'OK' if r['pos_ok'] else 'WRONG (column not at expected index)'}")
        print(f"      Source field: {r['src_field_actual']} ({'OK' if r['src_match'] else 'MISMATCH'})")
        if r["status"] == "DRIFT":
            print(f"      Expected: {r['expected']}")
            print(f"      Actual:   {r['actual']}")
        print()

    if all_pass:
        print(f"All {len(results)} [Import] formulas verified. {data_rows} data rows.")
        return
    misplaced = [r for r in results if not r["pos_ok"]]
    if misplaced:
        cols = ", ".join(r["col_letter"] for r in misplaced)
        print(f"{len(misplaced)}/{len(results)} columns are not where FORMULA_LAYOUT expects ({cols}).")
        print("  repair refuses those columns. Correct FORMULA_LAYOUT against the live header "
              "before repairing anything.")
    else:
        bad = sum(1 for r in results if r["status"] in ("DRIFT", "MISSING"))
        print(f"{bad}/{len(results)} formulas need repair. Run: sheet-manage.py repair --tab {tab_name}")


def cmd_repair(tab_name):
    """Repair [Import] column formulas to match expected layout."""
    layout = FORMULA_LAYOUT.get(tab_name, {})
    if not layout:
        print(f"No [Import] columns defined for {tab_name}.")
        return

    tab = TABS[tab_name]["sheet_tab"]
    print(f"Repairing {tab} [Import] formulas...\n")

    sheet_values = sheet_read(tab_name)
    if not sheet_values:
        print("ERROR: Sheet tab is empty.", file=sys.stderr)
        sys.exit(1)
    data_rows = len(sheet_values) - 1

    repaired = refused = 0
    for col_name, spec in layout.items():
        why = header_mismatch(sheet_values[0], col_name, spec)
        if why:
            print(f"  {spec['col_letter']}: {col_name} -- REFUSED, {why}. Nothing written.")
            refused += 1
            continue
        formula_rows = sheet_read_formulas(f"{tab}!{spec['col_letter']}2")
        actual = formula_rows[0][0] if formula_rows and formula_rows[0] else ""
        if actual == expected_formula(spec):
            print(f"  {spec['col_letter']}: {col_name} -- OK, skipping")
            continue

        formulas = [[expected_formula(spec, row=n)] for n in range(2, data_rows + 2)]
        range_str = f"{tab}!{spec['col_letter']}2:{spec['col_letter']}{data_rows + 1}"
        url = (f"https://sheets.googleapis.com/v4/spreadsheets/{sheet_id()}/values/"
               f"{urllib.parse.quote(range_str)}?valueInputOption=USER_ENTERED")
        result = api_call("PUT", url, data={"range": range_str, "majorDimension": "ROWS",
                                            "values": formulas})
        print(f"  {spec['col_letter']}: {col_name} -- repaired ({result.get('updatedCells', 0)} cells)")
        repaired += 1

    if refused:
        print(f"\n{repaired} columns repaired, {refused} refused. FORMULA_LAYOUT does not "
              "match the live header; correct it before running repair again.", file=sys.stderr)
        sys.exit(1)
    print(f"\n{repaired} columns repaired. Running verify to confirm...\n")
    cmd_verify(tab_name)


def cmd_schema(tab_name):
    """Show schema comparison for a tab."""
    config = TABS[tab_name]
    import_cols = get_import_columns(tab_name)
    sheet_values = sheet_read(tab_name)
    sheet_header = sheet_values[0] if sheet_values else []
    csv_fields, _ = csv_read(tab_name)

    print(f"--- {tab_name} ({config['sheet_tab']}) ---\n")
    print(f"{'#':<4} {'Sheet Column':<35} {'CSV Column':<35} {'Match'}")
    print(f"{'-'*4} {'-'*35} {'-'*35} {'-'*5}")
    csv_idx = 0
    for i, s in enumerate(sheet_header):
        if s in import_cols:
            print(f"{i+1:<4} {s:<35} {'(import)':<35} --")
        else:
            c = csv_fields[csv_idx] if csv_idx < len(csv_fields) else ""
            print(f"{i+1:<4} {s:<35} {c:<35} {'+' if s == c else 'X'}")
            csv_idx += 1
    while csv_idx < len(csv_fields):
        print(f"{'--':<4} {'(missing)':<35} {csv_fields[csv_idx]:<35} X")
        csv_idx += 1


def cmd_export_tab(sid, tab_name, output_path):
    """Export any Sheet tab of any Sheet to a local CSV file. Short rows are padded."""
    encoded = urllib.parse.quote(tab_name)
    url = f"https://sheets.googleapis.com/v4/spreadsheets/{sid}/values/{encoded}"
    values = api_call("GET", url).get("values", [])
    print(f"Exporting {tab_name} -> {output_path}")
    if not values:
        print("Sheet tab is empty.")
        return
    width = len(values[0])
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, quoting=csv.QUOTE_ALL)
        for row in values:
            w.writerow(row + [""] * (width - len(row)))
    print(f"OK: {len(values)} rows exported to {output_path}")


# --- Selftest ---

def selftest():
    fails = []
    n = [0]

    def ck(label, cond):
        n[0] += 1
        if not cond:
            fails.append(label)

    # Refusal: [Import] formula positions
    spec_o = FORMULA_LAYOUT["identities"]["last_exchange_date [Import]"]
    spec_q = FORMULA_LAYOUT["identities"]["last_exchange_context [Import]"]
    live = [""] * 14 + ["notes_extra"]
    ck("an authored column at the layout's letter is refused",
       "notes_extra" in (header_mismatch(live, "last_exchange_date [Import]", spec_o) or ""))
    ck("a column past the live header is refused",
       "no header" in (header_mismatch(live, "last_exchange_context [Import]", spec_q) or ""))
    ck("a column whose live header matches is allowed",
       header_mismatch([""] * 14 + ["last_exchange_date [Import]"],
                       "last_exchange_date [Import]", spec_o) is None)
    ck("header whitespace does not cause a refusal",
       header_mismatch([""] * 14 + [" last_exchange_date [Import] "],
                       "last_exchange_date [Import]", spec_o) is None)

    # Refusal: push exits 1 and writes nothing
    try:
        cmd_push("identities")
        ck("push refuses", False)
    except SystemExit as e:
        ck("push refuses", e.code == 1)

    # Layout agrees with the schema: the 14 Identity fields precede the [Import] columns
    schema = os.path.join(ROOT, "schemas", "relationship-schema.md")
    if os.path.exists(schema):
        with open(schema) as f:
            text = f.read()
        block = text.split("### Identity", 1)[1].split("### Exchange", 1)[0]
        fields = [ln.split("|")[2].strip() for ln in block.splitlines()
                  if ln.startswith("|") and ln.split("|")[1].strip().isdigit()]
        ck("schema lists 14 identity fields", len(fields) == 14)
        ck("first [Import] column sits right after the authored fields",
           spec_o["col_index"] == len(fields) + 1)

        # The Exchange layout follows the schema too: the authored fields come first,
        # Name [Import] follows them, and each most-recent lookup reads the column
        # its source field occupies on a schema-built Exchanges tab.
        xblock = text.split("### Exchange", 1)[1].split("### ", 1)[0]
        xfields = [ln.split("|")[2].strip() for ln in xblock.splitlines()
                   if ln.startswith("|") and ln.split("|")[1].strip().isdigit()]
        name_spec = FORMULA_LAYOUT["exchanges"]["Name [Import]"]
        ck("Name [Import] sits right after the authored exchange fields",
           name_spec["col_index"] == len(xfields) + 1
           and name_spec["col_letter"] == chr(ord("A") + len(xfields)))
        for col, spec in FORMULA_LAYOUT["identities"].items():
            first = ord(spec["filter_range"].split(":")[0].strip("$")) - ord("A")
            at = dict(enumerate(xfields))
            ck(f"{col} sorts on the schema's date column",
               at.get(first + spec["sort_col"] - 1) == "date")
            ck(f"{col} returns the schema's {spec['source_field']} column",
               at.get(first + spec["result_col"] - 1) == spec["source_field"])

    # Export fixture: [Import] column dropped, short row padded, authored data kept
    fixture = [
        ["person_id", "name", "last_exchange_date [Import]", "notes"],
        ["a1b2c3d4", "Ada Example", "2026-01-02", "met at a meetup"],
        ["e5f6a7b8", "Bo Sample"],
    ]
    header, rows = authored_rows(fixture, ["last_exchange_date [Import]"])
    ck("export drops [Import] columns", header == ["person_id", "name", "notes"])
    ck("export keeps authored values", rows[0]["notes"] == "met at a meetup")
    ck("export pads a short row", rows[1] == {"person_id": "e5f6a7b8", "name": "Bo Sample", "notes": ""})
    ck("export of no values is empty", authored_rows([], []) == ([], []))

    # CSV round trip through the real writer, in a throwaway dir
    with tempfile.TemporaryDirectory() as tmp:
        saved = TABS["identities"]["local_csv"]
        TABS["identities"]["local_csv"] = os.path.join(tmp, "identities.csv")
        try:
            csv_write("identities", header, rows)
            f2, r2 = csv_read("identities")
            ck("csv round trip preserves header and rows", f2 == header and r2 == rows)
        finally:
            TABS["identities"]["local_csv"] = saved

    # Diff fixture: one changed field, one CSV-only row, one Sheet-only row
    sheet = [["person_id", "name", "last_exchange_date [Import]"],
             ["a1", "Ada", "2026-01-02"], ["b2", "Bo", ""], ["c3", "Cy", ""]]
    csv_fields = ["person_id", "name"]
    csv_rows = [{"person_id": "a1", "name": "Ada L"}, {"person_id": "b2", "name": "Bo"},
                {"person_id": "d4", "name": "Di"}]
    d = compute_diff(sheet, csv_fields, csv_rows, "person_id", ["last_exchange_date [Import]"])
    ck("diff counts the changed field", d["field_changes"] == {"name": 1})
    ck("diff names the CSV-only row", d["csv_only_rows"] == ["d4"])
    ck("diff names the Sheet-only row", d["sheet_only_rows"] == ["c3"])
    ck("diff ignores [Import] columns in the schema comparison", d["schema_equal"])
    same = compute_diff(sheet[:3], csv_fields,
                        [{"person_id": "a1", "name": "Ada"}, {"person_id": "b2", "name": "Bo"}],
                        "person_id", ["last_exchange_date [Import]"])
    ck("diff of identical data is empty",
       not same["field_changes"] and not same["csv_only_rows"] and not same["sheet_only_rows"])

    # Formulas
    ck("sortn formula text", expected_formula(spec_o) ==
       '=IFERROR(INDEX(SORTN(FILTER(Exchanges!$B:$B,Exchanges!$A:$A=$A2),1,0,1,FALSE),1,1),"")')
    ck("vlookup formula text", expected_formula(FORMULA_LAYOUT["exchanges"]["Name [Import]"], row=5) ==
       '=IFERROR(VLOOKUP($A5,Identities!$A:$Q,2,FALSE),"")')

    # Config: a missing Sheet id is refused and the message names what to set
    try:
        load_config(env={}, config_path=os.path.join(ROOT, "no-such-config.json"))
        ck("missing sheet id is refused", False)
    except ConfigError as e:
        ck("missing sheet id is refused", True)
        ck("refusal names PAI_SHEET_ID", "PAI_SHEET_ID" in str(e))
        ck("refusal names the config file", "sheet-config.json" in str(e) or "no-such-config.json" in str(e))
    ck("PAI_SHEET_ID is read", load_config(env={"PAI_SHEET_ID": "abc"},
                                           config_path=os.path.join(ROOT, "no-such-config.json"))["sheet_id"] == "abc")
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, "c.json")
        with open(p, "w") as f:
            json.dump({"sheet_id": "from-file", "tabs": {"identities": "People"}}, f)
        cfg = load_config(env={}, config_path=p)
        ck("config file supplies the id and tab names",
           cfg["sheet_id"] == "from-file" and cfg["tabs"]["identities"] == "People"
           and cfg["tabs"]["exchanges"] == "Exchanges")

    # Credentials: a file that is not JSON, or has no access token, is a CONFIG
    # refusal (exit 2), never a traceback
    global CREDENTIALS_FILE
    saved_creds = CREDENTIALS_FILE
    with tempfile.TemporaryDirectory() as tmp:
        for label, content in (("no access token", "{}"), ("not JSON", "not json"),
                               ("not an object", "[]")):
            CREDENTIALS_FILE = os.path.join(tmp, "creds.json")
            with open(CREDENTIALS_FILE, "w") as f:
                f.write(content)
            try:
                get_token()
                ck(f"credentials file with {label} is refused", False)
            except SystemExit as e:
                ck(f"credentials file with {label} is refused", e.code == 2)
            except Exception:
                ck(f"credentials file with {label} is refused", False)
    CREDENTIALS_FILE = saved_creds

    # Token refresh: the three secrets reach curl form-encoded on stdin, and neither
    # they nor the new access token appear in any argument list. curl is replaced
    # by a recorder, so nothing leaves this machine.
    with tempfile.TemporaryDirectory() as tmp:
        dummy = {"client_id": "id&x=1", "client_secret": "s=ecret&more",
                 "refresh_token": "re/fresh+tok en"}
        creds = os.path.join(tmp, "creds.json")
        with open(creds, "w") as f:
            json.dump(dummy, f)
        fake = os.path.join(tmp, "curl")
        with open(fake, "w") as f:
            f.write('#!/usr/bin/env bash\n'
                    'printf "%s\\n" "$*" >> "$FAKE_CURL_LOG.argv"\n'
                    'cat >> "$FAKE_CURL_LOG.stdin"; printf "\\n" >> "$FAKE_CURL_LOG.stdin"\n'
                    'case "$*" in *oauth2*) printf \'{"access_token":"new-token-value","expires_in":3599}\';;'
                    ' *) printf 200;; esac\n')
        os.chmod(fake, 0o755)
        log = os.path.join(tmp, "log")
        run = subprocess.run(
            ["bash", REFRESH_TOOL], capture_output=True, text=True,
            stdin=subprocess.DEVNULL, timeout=60,
            env=dict(os.environ, PATH=tmp + os.pathsep + os.environ.get("PATH", ""),
                     PAI_CREDENTIALS_FILE=creds, FAKE_CURL_LOG=log))
        argv = open(log + ".argv").read() if os.path.exists(log + ".argv") else ""
        stdin = open(log + ".stdin").read() if os.path.exists(log + ".stdin") else ""
        ck("token refresh succeeds against the recorder", run.returncode == 0)
        ck("no secret appears in a curl argument list",
           bool(argv) and not any(v in argv for v in list(dummy.values()) + ["new-token-value"]))
        sent = urllib.parse.parse_qs(stdin.splitlines()[0] if stdin else "", strict_parsing=False)
        ck("the grant body is form-encoded",
           all(sent.get(k) == [v] for k, v in dummy.items())
           and sent.get("grant_type") == ["refresh_token"])
        ck("no secret appears in the refresh output",
           not any(v in run.stdout + run.stderr for v in list(dummy.values()) + ["new-token-value"]))
        with open(creds) as f:
            ck("the new access token is saved to the credentials file",
               json.load(f).get("access_token") == "new-token-value")

    for label in fails:
        print("FAIL:", label)
    print("selftest:", f"FAIL ({len(fails)} of {n[0]})" if fails else f"PASS ({n[0]} checks)")
    return 1 if fails else 0


# --- Main ---

def main():
    if "--selftest" in sys.argv[1:]:
        sys.exit(selftest())
    parser = argparse.ArgumentParser(description="Relationships Sheet management")
    parser.add_argument("command", choices=["export", "push", "diff", "status", "schema", "verify",
                                            "repair", "export-tab", "selftest"])
    parser.add_argument("--tab", default="identities",
                        help="Tab to operate on (default: identities). For export-tab, the Sheet tab name.")
    parser.add_argument("--sheet-id", default=None, help="Sheet ID for export-tab.")
    parser.add_argument("--out", default=None, help="Output CSV path for export-tab.")
    args = parser.parse_args()

    if args.command == "selftest":
        sys.exit(selftest())
    if args.command == "export-tab":
        if not args.sheet_id:
            parser.error("--sheet-id is required for export-tab")
        if not args.out:
            parser.error("--out is required for export-tab")
        cmd_export_tab(args.sheet_id, args.tab, args.out)
        return
    if args.command == "status":
        cmd_status()
        return
    if args.tab not in TABS:
        parser.error(f"--tab must be one of: {', '.join(TABS)}")
    {"export": cmd_export, "push": cmd_push, "diff": cmd_diff, "schema": cmd_schema,
     "verify": cmd_verify, "repair": cmd_repair}[args.command](args.tab)


if __name__ == "__main__":
    main()

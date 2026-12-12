# Enrichment Rules Registry

## Purpose

Declared rules for Cross Enrichment -- both lateral (field-to-field within an entity) and vertical (external source to entity). Rules fire during data ingestion, session work, and explicit enrichment passes.

## Schema

| Field | Description |
|---|---|
| Rule Name | Short identifier. |
| Type | Lateral or Vertical. |
| Source | Source field (lateral) or source channel/import (vertical). |
| Target | Target field to enrich. |
| Condition | When the rule fires. |
| Confidence | authoritative (direct mapping, safe to write) or inferred (contextual, requires qualification). |

## Lateral Rules

| Rule Name | Source | Target | Condition | Confidence |
|---|---|---|---|---|
| exchange-channel-to-channels | last_exchange_channel | channels | Source channel not in target list | authoritative |
| phone-normalization | phone | phone | Value does not match standard format | authoritative |

## Vertical Rules

| Rule Name | Source | Target | Condition | Confidence |
|---|---|---|---|---|
| gmail-biographical | Gmail signature / profile | email, phone | Target empty or source adds new values | authoritative |
| calendar-exchange | Google Calendar event | Exchange Log | Meeting with known contact | authoritative |
| event-attendance-to-channels | Event attendance | channels | Attended event, in-person not in channels | authoritative |

## Enrichment Log

Every enrichment write is logged in the Enrichment tab. The log records field-level provenance: what was written, which rule fired, confidence level, source, and date.

## Notes

- Rules are a starting point. The Principal adds rules as enrichment patterns emerge from real work.
- Lateral rules fire automatically during any enrichment pass.
- Vertical rules fire when new data arrives from external sources.
- The Principal may add domain-specific rules as branches develop.

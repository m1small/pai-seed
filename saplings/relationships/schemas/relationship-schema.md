# Relationship Schema

## Purpose

Defines the structure for relationship management entity types. Governs the Relationships bough data stores.

## Entity Types

### Identity

The canonical record for a person in the Principal's relationship graph.

| # | Field | Type | Required | Description |
|---|---|---|---|---|
| 1 | person_id | text | yes | Unique identifier (8-char hex). |
| 2 | name | text | yes | Display name. |
| 3 | email | text | no | Email address(es). Semicolon-delimited if multiple. |
| 4 | phone | text | no | Phone number(s). Semicolon-delimited if multiple. |
| 5 | organization | text | no | Current primary organization. |
| 6 | title | text | no | Current primary title/role. |
| 7 | location | text | no | Primary location (city, state/country). |
| 8 | linkedin_url | text | no | LinkedIn profile URL. |
| 9 | channels | list | no | Active communication channels (email, linkedin, slack, phone, video, calendar, in-person). Semicolon-delimited. |
| 10 | communities | list | no | Named groups this person belongs to. Semicolon-delimited. |
| 11 | provenance_summary | text | no | How this person entered the graph. Free text. |
| 12 | birthday | date | no | Birthday (YYYY-MM-DD or --MM-DD). Only from authoritative sources. |
| 13 | other_profiles | list | no | Non-LinkedIn profile URLs/handles. Semicolon-delimited. |
| 14 | notes | text | no | Free-form notes about this person. |

**Sheet-only [Import] columns** (formula crosswires from Exchanges tab; they follow the 14 fields, at columns O-Q):
- last_exchange_date [Import] -- Most recent Exchange date.
- last_exchange_channel [Import] -- Most recent Exchange channel.
- last_exchange_context [Import] -- Most recent Exchange summary.

### Exchange

A communication event between the Principal and a contact.

| # | Field | Type | Required | Description |
|---|---|---|---|---|
| 1 | person_id | text | yes | Identity of the other party. |
| 2 | date | date | yes | Date of exchange (YYYY-MM-DD). |
| 3 | channel | enum | yes | email, phone, video, slack, in-person, linkedin, calendar, other. |
| 4 | direction | enum | yes | inbound, outbound, mutual. |
| 5 | context | text | yes | What happened. Brief summary. |

**Sheet-only [Import] columns** (formula crosswires from Identities tab; they follow the 5 fields, at column F):
- Name [Import] -- VLOOKUP from Identities.

### Enrichment Log Entry

Field-level provenance for data writes.

| # | Field | Type | Required | Description |
|---|---|---|---|---|
| 1 | person_id | text | yes | Entity enriched. |
| 2 | field | text | yes | Target field name. |
| 3 | value | text | yes | Value written. |
| 4 | rule | text | yes | Enrichment rule name or "manual". |
| 5 | confidence | enum | yes | authoritative, inferred. |
| 6 | source | text | yes | Human-readable source description. |
| 7 | timestamp | datetime | yes | ISO 8601 UTC. |

## Source Trust Hierarchy

| Tier | Name | Examples | Write Authority |
|---|---|---|---|
| 1 | First-Party | Direct Principal input, platform data from connected tools | Write directly. |
| 2 | Second-Party | Platform data where the subject is not the provider | Cross-reference for biographical claims. |
| 3 | Third-Party | Web search, public pages | Flag as unverified. Do not write to identity fields until confirmed. |

## Notes

- Identity fields are never duplicated in other stores. Other stores carry person_id as a join key.
- The schema is a starting point. The Principal extends it as their needs evolve.
- Fields the Principal does not need can remain empty indefinitely. An empty field is accurate.

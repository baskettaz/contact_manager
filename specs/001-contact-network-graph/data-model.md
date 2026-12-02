# Data Model: Contact Network Graph

Revision 2. Changes from revision 1: `relation_key` added and used for uniqueness and identity
(analysis I1, research R3); cloud fields renamed to `first_` and `second_` (N1); the tombstone
function is the single `record_deletion` (T1, research R12).

## Entities

### Contact (existing, owned by `core/contacts.py`)

| Field | Type | Notes |
|-------|------|-------|
| `id` | INTEGER PK | Local only. Never exported or used for cross-device matching. |
| `sync_id` | TEXT UNIQUE | Stable cross-device identity. Assigned by `ensure_sync_schema` and the tracking calls. |
| `updated_at` | TEXT (UTC ISO-8601, microseconds) | Set in the same transaction as every save. |
| profile fields | TEXT | Existing columns. Display name is `full_name`, falling back to first and last name. |

### Connection (new, owned by `core/connections.py`)

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| `id` | INTEGER PK | | Local only. |
| `sync_id` | TEXT UNIQUE | NOT NULL | SHA-256 hex of `first_contact_sync_id|second_contact_sync_id|relation_key` (research R3). |
| `first_contact_id` | INTEGER FK | NOT NULL, `REFERENCES contacts(id) ON DELETE CASCADE` | The contact with the lower local `id`. |
| `second_contact_id` | INTEGER FK | NOT NULL, `REFERENCES contacts(id) ON DELETE CASCADE` | The contact with the higher local `id`. |
| `relation` | TEXT | NOT NULL, `CHECK (length(trim(relation)) > 0)` | The text the user typed, trimmed. A blank input is stored as `"other"` (spec edge case). Predefined or custom label (FR-001). |
| `relation_key` | TEXT | NOT NULL | Normalized relation: `" ".join(relation.split()).casefold()`. Used for uniqueness and identity. |
| `note` | TEXT | NOT NULL DEFAULT `''` | Optional (FR-002). |
| `updated_at` | TEXT | NOT NULL | Same format and rule as contacts. |

**Invariants**:
- `first_contact_id < second_contact_id` (no self-links, FR-006; canonical local order).
- `UNIQUE (first_contact_id, second_contact_id, relation_key)` (FR-007). Enforced by the database.
- `relation_key` is always derived from `relation` by the single function in `core/connections.py`.
  No other code computes it.
- Both endpoints always exist: foreign keys cascade on contact deletion (FR-014).

**Predefined relations**: `colleague`, `friend`, `introduced by`, `family`, `other`, held as constants in
`core/connections.py`. Custom labels are stored as text. No table is needed for a fixed list (KISS).

### Tombstone (existing table, reused)

`sync_tombstones (sync_id TEXT PRIMARY KEY, deleted_at TEXT NOT NULL)` holds tombstones for contacts and
connections. Their `sync_id` values are distinct hashes, so one table is enough. No column change.

### Network (derived, not stored)

The set of contacts and connections viewed as a graph. Built on demand by `core/graph.py` from the two
tables. Never persisted separately, so it cannot drift from its sources.

## Schema changes

Added inside `init_database` (`core/database.py`, constitution III), in this order:

```sql
CREATE TABLE IF NOT EXISTS connections (
    id INTEGER PRIMARY KEY,
    sync_id TEXT NOT NULL UNIQUE,
    first_contact_id INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
    second_contact_id INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
    relation TEXT NOT NULL CHECK (length(trim(relation)) > 0),
    relation_key TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL,
    CHECK (first_contact_id < second_contact_id),
    UNIQUE (first_contact_id, second_contact_id, relation_key)
);
CREATE INDEX IF NOT EXISTS connections_first ON connections(first_contact_id);
CREATE INDEX IF NOT EXISTS connections_second ON connections(second_contact_id);
```

`PRAGMA foreign_keys = ON` is set in `get_connection` (T0.1). Without it, the cascade does not run.

**Migration safety**: every statement is `IF NOT EXISTS`, so `init_database` is idempotent. It only adds
a table, so no existing row changes.

## Write-path rules (constitution IV)

| Operation | Required in the same transaction |
|-----------|----------------------------------|
| Create connection | `INSERT` (computing `relation_key` and `sync_id`), then `touch` for the connection |
| Edit note only | `UPDATE note`, then `touch` (identity unchanged) |
| Edit relation | `record_deletion` for the old `sync_id`, `DELETE` the old row, `INSERT` the new identity, `touch` |
| Remove connection | `record_deletion` for the connection's `sync_id`, then `DELETE` |
| Delete contact | `record_deletion` for the contact, then `DELETE` (connections cascade locally; other devices drop them in the repair step, research R4) |

`touch` and `record_deletion` are the functions in `core/sync/local.py`.

## Cloud representation

See `contracts/sync-document-v2.md`. Connections are records keyed by their `sync_id`. They reference
contacts only by contact `sync_id`, using `first_contact_sync_id` and `second_contact_sync_id` in byte
order. Receivers recompute `sync_id` from those fields and `relation_key`, and reject any record that does
not match.

## State transitions

Connection lifecycle: `absent` to `present` (create); `present` to `present` (edit note: same identity,
newer `updated_at`); `present` to `absent` (remove, or contact deletion). A relation edit is
`present(A)` to `absent(A)` plus `present(B)`, in one transaction, with a tombstone for A.

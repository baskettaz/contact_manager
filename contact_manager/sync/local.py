"""Reads and writes sync state in the local SQLite database."""

from __future__ import annotations

import base64
import sqlite3
from datetime import UTC, datetime
from uuid import uuid4

from contact_manager.sync.merge import Record

FIELDS = (
    "full_name",
    "first_name",
    "last_name",
    "title",
    "company",
    "role",
    "category",
    "location",
    "country",
    "linkedin",
    "github",
    "notes",
)
METHOD_KINDS = ("phone", "email", "website")


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


def ensure_sync_schema(conn: sqlite3.Connection) -> None:
    """Add sync columns and tombstones, and give every contact an ID and timestamp."""
    columns = {row[1] for row in conn.execute("PRAGMA table_info(contacts)")}
    if "sync_id" not in columns:
        conn.execute("ALTER TABLE contacts ADD COLUMN sync_id TEXT")
    if "updated_at" not in columns:
        conn.execute("ALTER TABLE contacts ADD COLUMN updated_at TEXT")
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS contacts_sync_id ON contacts(sync_id)"
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sync_tombstones (
            sync_id TEXT PRIMARY KEY,
            deleted_at TEXT NOT NULL
        )
        """
    )
    now = utc_now()
    missing = conn.execute(
        "SELECT id FROM contacts WHERE sync_id IS NULL OR TRIM(sync_id) = ''"
    ).fetchall()
    for (contact_id,) in missing:
        conn.execute(
            "UPDATE contacts SET sync_id = ?, updated_at = ? WHERE id = ?",
            (uuid4().hex, now, contact_id),
        )
    conn.execute("UPDATE contacts SET updated_at = ? WHERE updated_at IS NULL", (now,))


def touch_contact(conn: sqlite3.Connection, contact_id: int) -> None:
    """Mark a contact as changed now. Call inside the same transaction as the edit."""
    conn.execute(
        "UPDATE contacts SET updated_at = ?, sync_id = COALESCE(sync_id, ?) WHERE id = ?",
        (utc_now(), uuid4().hex, contact_id),
    )


def record_deletion(conn: sqlite3.Connection, contact_id: int) -> None:
    """Remember a deletion so the other side deletes the contact too."""
    row = conn.execute(
        "SELECT sync_id FROM contacts WHERE id = ?", (contact_id,)
    ).fetchone()
    if row is not None and row[0]:
        conn.execute(
            "INSERT OR REPLACE INTO sync_tombstones (sync_id, deleted_at) VALUES (?, ?)",
            (row[0], utc_now()),
        )


def export_state(conn: sqlite3.Connection) -> tuple[dict[str, Record], dict[str, str]]:
    cursor = conn.execute(
        "SELECT id, sync_id, updated_at, photo, " + ", ".join(FIELDS) + " FROM contacts"
    )
    columns = [description[0] for description in cursor.description]
    records: dict[str, Record] = {}
    for values in cursor.fetchall():
        row = dict(zip(columns, values, strict=True))
        record: Record = {
            "sync_id": row["sync_id"],
            "updated_at": row["updated_at"],
            "photo": base64.b64encode(row["photo"]).decode("ascii")
            if row["photo"]
            else None,
        }
        for field in FIELDS:
            record[field] = row[field] or ""
        for kind in METHOD_KINDS:
            record[kind] = [
                value
                for (value,) in conn.execute(
                    "SELECT value FROM contact_methods "
                    "WHERE contact_id = ? AND kind = ? ORDER BY position",
                    (row["id"], kind),
                )
            ]
        records[str(row["sync_id"])] = record

    tombstones = {
        sync_id: deleted_at
        for sync_id, deleted_at in conn.execute(
            "SELECT sync_id, deleted_at FROM sync_tombstones"
        )
    }
    return records, tombstones


def apply_state(
    conn: sqlite3.Connection,
    local_records: dict[str, Record],
    records: dict[str, Record],
    tombstones: dict[str, str],
) -> tuple[int, int, int]:
    """Make the local database match the merged state. Returns (added, updated, deleted)."""
    added = updated = deleted = 0
    for sync_id, record in records.items():
        existing = conn.execute(
            "SELECT id, updated_at FROM contacts WHERE sync_id = ?", (sync_id,)
        ).fetchone()
        if existing is not None and existing[1] == record["updated_at"]:
            continue
        _write_contact(conn, existing[0] if existing else None, sync_id, record)
        if existing is None:
            added += 1
        else:
            updated += 1

    for sync_id in set(local_records) - set(records):
        conn.execute("DELETE FROM contacts WHERE sync_id = ?", (sync_id,))
        deleted += 1

    conn.execute("DELETE FROM sync_tombstones")
    conn.executemany(
        "INSERT INTO sync_tombstones (sync_id, deleted_at) VALUES (?, ?)",
        list(tombstones.items()),
    )
    return added, updated, deleted


def _write_contact(
    conn: sqlite3.Connection,
    contact_id: int | None,
    sync_id: str,
    record: Record,
) -> int:
    values = [str(record.get(field) or "") for field in FIELDS]
    photo = base64.b64decode(str(record["photo"])) if record.get("photo") else None
    updated_at = str(record["updated_at"])
    if contact_id is None:
        placeholders = ", ".join("?" for _ in FIELDS)
        cursor = conn.execute(
            f"INSERT INTO contacts (sync_id, updated_at, photo, {', '.join(FIELDS)}) "
            f"VALUES (?, ?, ?, {placeholders})",
            (sync_id, updated_at, photo, *values),
        )
        contact_id = cursor.lastrowid
        if contact_id is None:
            raise RuntimeError("Could not determine the ID of the synced contact.")
    else:
        assignments = ", ".join(f"{field} = ?" for field in FIELDS)
        conn.execute(
            f"UPDATE contacts SET {assignments}, photo = ?, updated_at = ? WHERE id = ?",
            (*values, photo, updated_at, contact_id),
        )

    conn.execute("DELETE FROM contact_methods WHERE contact_id = ?", (contact_id,))
    for kind in METHOD_KINDS:
        values_for_kind = record.get(kind) or []
        conn.executemany(
            "INSERT INTO contact_methods (contact_id, kind, position, value) "
            "VALUES (?, ?, ?, ?)",
            [
                (contact_id, kind, position, str(value))
                for position, value in enumerate(values_for_kind)
            ],
        )
    return contact_id

"""Two-way contact sync between the local database and a remote store."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Any, Protocol

from contact_manager.sync.local import apply_state, export_state
from contact_manager.sync.merge import Record, merge

FORMAT = "contact-manager-sync"
VERSION = 1


class SyncError(Exception):
    """A sync failed in a way the user should see."""


class RemoteStore(Protocol):
    def read(self) -> dict[str, Any] | None: ...

    def write(self, document: dict[str, Any]) -> None: ...


@dataclass(frozen=True)
class SyncResult:
    added: int
    updated: int
    deleted: int
    total: int


def parse_document(
    document: dict[str, Any] | None,
) -> tuple[dict[str, Record], dict[str, str]]:
    if document is None:
        return {}, {}
    if document.get("format") != FORMAT or document.get("version") != VERSION:
        raise SyncError("The file on Google Drive is not a Contact Manager sync file.")
    records: dict[str, Record] = {}
    for record in document.get("contacts", []):
        if not record.get("sync_id") or not record.get("updated_at"):
            raise SyncError("The sync file contains a contact without an ID or time.")
        records[str(record["sync_id"])] = record
    tombstones = {str(k): str(v) for k, v in document.get("tombstones", {}).items()}
    return records, tombstones


def build_document(
    records: dict[str, Record], tombstones: dict[str, str]
) -> dict[str, Any]:
    return {
        "format": FORMAT,
        "version": VERSION,
        "contacts": [records[sync_id] for sync_id in sorted(records)],
        "tombstones": dict(sorted(tombstones.items())),
    }


def sync_contacts(conn: sqlite3.Connection, store: RemoteStore) -> SyncResult:
    local_records, local_tombstones = export_state(conn)
    remote_records, remote_tombstones = parse_document(store.read())
    merged = merge(local_records, local_tombstones, remote_records, remote_tombstones)

    added, updated, deleted = apply_state(
        conn, local_records, merged.records, merged.tombstones
    )
    conn.commit()
    # Local changes are committed before the remote write, so a failed upload
    # is simply repeated on the next sync.
    store.write(build_document(merged.records, merged.tombstones))
    return SyncResult(
        added=added, updated=updated, deleted=deleted, total=len(merged.records)
    )

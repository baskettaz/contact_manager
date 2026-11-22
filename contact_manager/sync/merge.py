"""Pure merge rules for contact sync. No database or network access here.

Every contact has a stable ``sync_id`` and an ``updated_at`` timestamp (UTC,
ISO 8601). Deletions are kept as tombstones: ``sync_id -> deleted_at``. For
each ``sync_id`` the most recent event wins: a record update or a deletion.
A record and a deletion with the same timestamp favour the record.
"""

from __future__ import annotations

from dataclasses import dataclass

Record = dict[str, object]


@dataclass(frozen=True)
class MergeResult:
    records: dict[str, Record]
    tombstones: dict[str, str]


def merge(
    local_records: dict[str, Record],
    local_tombstones: dict[str, str],
    remote_records: dict[str, Record],
    remote_tombstones: dict[str, str],
) -> MergeResult:
    records: dict[str, Record] = {}
    tombstones: dict[str, str] = {}
    all_ids = (
        set(local_records)
        | set(remote_records)
        | set(local_tombstones)
        | set(remote_tombstones)
    )
    for sync_id in all_ids:
        events: list[tuple[str, Record | None]] = []
        if sync_id in local_records:
            record = local_records[sync_id]
            events.append((str(record["updated_at"]), record))
        if sync_id in remote_records:
            record = remote_records[sync_id]
            events.append((str(record["updated_at"]), record))
        if sync_id in local_tombstones:
            events.append((local_tombstones[sync_id], None))
        if sync_id in remote_tombstones:
            events.append((remote_tombstones[sync_id], None))

        timestamp, winner = max(
            events, key=lambda event: (event[0], event[1] is not None)
        )
        if winner is None:
            tombstones[sync_id] = timestamp
        else:
            records[sync_id] = winner
    return MergeResult(records=records, tombstones=tombstones)

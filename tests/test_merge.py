from contact_manager.sync.merge import merge


def record(sync_id, updated_at, name="Name"):
    return {"sync_id": sync_id, "updated_at": updated_at, "full_name": name}


def test_newer_local_record_wins():
    result = merge(
        {"a": record("a", "2026-01-02", "Local")},
        {},
        {"a": record("a", "2026-01-01", "Remote")},
        {},
    )
    assert result.records["a"]["full_name"] == "Local"
    assert result.tombstones == {}


def test_newer_remote_record_wins():
    result = merge(
        {"a": record("a", "2026-01-01", "Local")},
        {},
        {"a": record("a", "2026-01-02", "Remote")},
        {},
    )
    assert result.records["a"]["full_name"] == "Remote"


def test_newer_tombstone_deletes_older_record():
    result = merge(
        {"a": record("a", "2026-01-01")},
        {"a": "2026-01-03"},
        {"a": record("a", "2026-01-02")},
        {},
    )
    assert "a" not in result.records
    assert result.tombstones == {"a": "2026-01-03"}


def test_newer_record_restores_older_tombstone():
    result = merge(
        {"a": record("a", "2026-01-05", "Restored")},
        {},
        {},
        {"a": "2026-01-03"},
    )
    assert result.records["a"]["full_name"] == "Restored"
    assert result.tombstones == {}


def test_record_beats_tombstone_with_same_timestamp():
    result = merge({"a": record("a", "2026-01-03")}, {}, {}, {"a": "2026-01-03"})
    assert "a" in result.records


def test_contacts_present_on_one_side_are_kept():
    result = merge(
        {"a": record("a", "2026-01-01")},
        {},
        {"b": record("b", "2026-01-01")},
        {},
    )
    assert set(result.records) == {"a", "b"}

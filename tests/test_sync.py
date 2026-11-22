"""End-to-end sync between two local databases sharing one fake remote store."""

import json
import sqlite3
from pathlib import Path

import pytest

import contact_manager.gui.contact_book_app as app
from contact_manager.sync.local import record_deletion, touch_contact
from contact_manager.sync.service import SyncError, parse_document, sync_contacts


class MemoryStore:
    """Stands in for Google Drive: keeps the last written document as JSON."""

    def __init__(self) -> None:
        self.payload: str | None = None

    def read(self):
        return None if self.payload is None else json.loads(self.payload)

    def write(self, document) -> None:
        self.payload = json.dumps(document)


@pytest.fixture
def open_db(tmp_path, monkeypatch):
    original = app.DB_PATH
    monkeypatch.setattr(app, "DB_PATH", original)

    def open_named(name: str) -> sqlite3.Connection:
        app.DB_PATH = tmp_path / name
        conn = app.get_connection()
        app.init_database(seed_if_empty=False)
        return conn

    yield open_named
    app.DB_PATH = original


def add_contact(conn, name, phone=None, photo=None):
    first, last = name.split(" ", 1)
    cursor = conn.execute(
        "INSERT INTO contacts (full_name, first_name, last_name, country, photo) "
        "VALUES (?, ?, ?, 'Bulgaria', ?)",
        (name, first, last, photo),
    )
    contact_id = cursor.lastrowid
    if phone:
        conn.execute(
            "INSERT INTO contact_methods (contact_id, kind, position, value) "
            "VALUES (?, 'phone', 0, ?)",
            (contact_id, phone),
        )
    touch_contact(conn, contact_id)
    conn.commit()
    return contact_id


def rename(conn, old, new):
    contact_id = conn.execute(
        "SELECT id FROM contacts WHERE full_name = ?", (old,)
    ).fetchone()[0]
    first, last = new.split(" ", 1)
    conn.execute(
        "UPDATE contacts SET full_name = ?, first_name = ?, last_name = ? WHERE id = ?",
        (new, first, last, contact_id),
    )
    touch_contact(conn, contact_id)
    conn.commit()


def names(conn):
    return [
        row[0]
        for row in conn.execute("SELECT full_name FROM contacts ORDER BY full_name")
    ]


def test_contact_round_trips_between_devices(open_db):
    store = MemoryStore()
    a = open_db("a.db")
    b = open_db("b.db")
    add_contact(a, "Maria Petrova", phone="+359 88 234 5678", photo=b"\xff\xd8photo")

    first = sync_contacts(a, store)
    assert (first.added, first.total) == (0, 1)

    result = sync_contacts(b, store)
    assert (result.added, result.total) == (1, 1)
    row = b.execute(
        "SELECT full_name, photo FROM contacts WHERE full_name = 'Maria Petrova'"
    ).fetchone()
    assert row[1] == b"\xff\xd8photo"
    phone = b.execute(
        "SELECT value FROM contact_methods WHERE kind = 'phone'"
    ).fetchone()[0]
    assert phone == "+359 88 234 5678"


def test_edits_flow_both_ways(open_db):
    store = MemoryStore()
    a = open_db("a.db")
    b = open_db("b.db")
    add_contact(a, "Alex Dimitrov")
    sync_contacts(a, store)
    sync_contacts(b, store)

    rename(b, "Alex Dimitrov", "Alexander Dimitrov")
    sync_contacts(b, store)
    result = sync_contacts(a, store)
    assert result.updated == 1
    assert names(a) == ["Alexander Dimitrov"]


def test_contacts_created_on_both_sides_are_merged(open_db):
    store = MemoryStore()
    a = open_db("a.db")
    b = open_db("b.db")
    add_contact(a, "Ada Lovelace")
    add_contact(b, "Grace Hopper")
    sync_contacts(a, store)
    sync_contacts(b, store)
    sync_contacts(a, store)
    assert names(a) == ["Ada Lovelace", "Grace Hopper"]
    assert names(b) == ["Ada Lovelace", "Grace Hopper"]


def test_deletion_propagates(open_db):
    store = MemoryStore()
    a = open_db("a.db")
    b = open_db("b.db")
    contact_id = add_contact(a, "Old Contact")
    sync_contacts(a, store)
    sync_contacts(b, store)
    assert names(b) == ["Old Contact"]

    record_deletion(a, contact_id)
    a.execute("DELETE FROM contacts WHERE id = ?", (contact_id,))
    a.commit()
    sync_contacts(a, store)

    result = sync_contacts(b, store)
    assert result.deleted == 1
    assert names(b) == []


def test_sync_is_idempotent(open_db):
    store = MemoryStore()
    a = open_db("a.db")
    add_contact(a, "Stable Person", phone="+359 1")
    sync_contacts(a, store)
    first_payload = store.payload
    again = sync_contacts(a, store)
    assert (again.added, again.updated, again.deleted) == (0, 0, 0)
    assert store.payload == first_payload


def test_rejects_foreign_document():
    with pytest.raises(SyncError):
        parse_document({"format": "something-else", "version": 1})


def test_store_payload_is_plain_json(open_db):
    store = MemoryStore()
    a = open_db("a.db")
    add_contact(a, "Json Check")
    sync_contacts(a, store)
    document = json.loads(store.payload)
    assert document["format"] == "contact-manager-sync"
    assert Path(app.DB_PATH).name == "a.db"

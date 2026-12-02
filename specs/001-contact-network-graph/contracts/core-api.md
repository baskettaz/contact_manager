# Contract: Core Public API

The core package `contact_manager.core` is the only supported entry point for contact, connection,
graph, and sync logic (spec FR-021, FR-022). Any caller, including the PyQt6 windows, a script, or a
future separate distribution, uses this API and nothing deeper.

**Import rule**: `contact_manager.core` MUST NOT import any GUI toolkit or cloud SDK module. Only
`contact_manager.gui` and `contact_manager.adapters` may do so. (Enforced by code review, per the
clarification recorded in the spec.)

**Stability**: names exported from `contact_manager/core/__init__.py` are the public API. Everything
else under `core/` is internal and may change without notice.

## Entry point

```python
class ContactBook:
    """Facade over contacts, connections, graph queries, and sync.

    Holds one SQLite database. Each method runs in its own transaction and leaves the
    database consistent when it raises.
    """

    @classmethod
    def open(cls, database_path: Path) -> ContactBook: ...
    def close(self) -> None: ...
```

The database path is passed explicitly. The core keeps no module-level path state.

## Contacts

```python
def list_contacts(self) -> list[ContactSummary]: ...
def search_contacts(self, text: str) -> list[ContactSummary]: ...      # CASEFOLD matching
def get_contact(self, contact_id: int) -> Contact: ...                  # raises ContactNotFound
def save_contact(self, contact: Contact) -> int: ...                    # returns contact id
def delete_contact(self, contact_id: int) -> None: ...                  # cascades connections
```

`save_contact` and `delete_contact` run the tracking calls required by the sync design in the same
transaction (touch and record_deletion).

## Connections

```python
def connections_of(self, contact_id: int) -> list[Connection]: ...
def add_connection(
    self, first_id: int, second_id: int, relation: str, note: str = ""
) -> Connection: ...           # raises ConnectionRejected
def update_connection_note(self, connection_id: int, note: str) -> Connection: ...
def change_connection_relation(self, connection_id: int, relation: str) -> Connection: ...
def remove_connection(self, connection_id: int) -> None: ...
```

`ConnectionRejected.reason` is one of `"self_link"` or `"duplicate"`. A blank `relation` is not an error:
it is stored as `"other"` (spec edge case on blank relations).

## Graph queries (pure logic over stored data)

```python
def ego_network(
    self, contact_id: int, relation: str | None = None, limit: int = 50
) -> EgoNetwork: ...        # FR-008, FR-013, FR-018
def shortest_chain(self, start_id: int, end_id: int) -> ChainResult | None: ...   # FR-010, FR-011
```

`ego_network` returns at most `limit` neighbors ordered by `updated_at` descending, and reports how
many were left out so the caller can offer "show more".

## Sync

```python
def create_sync_keys(self, passphrase: str) -> RecoveryKey: ...
def unlock_sync(self, secret: str) -> DataKey: ...           # passphrase or recovery key
def sync(self, store: RemoteStore, key: DataKey, confirmed: bool = False) -> SyncResult: ...
# On the first upload from a plain-text (version 1) cloud copy, returns no result and raises
# UploadNotConfirmed carrying a CloudPreview, unless confirmed is True (spec FR-023).
# Failed syncs are reported through SyncError; retry timing is the caller's responsibility
# (core/sync/retry.py provides the schedule).
```

`RemoteStore` is the protocol `read() -> dict | None` and `write(document: dict) -> None`. The
Google Drive adapter implements it. `DataKey` is opaque bytes wrapped in a type so callers cannot
mix it up with other secrets. The core never reads or writes the OS keystore; the caller stores
`DataKey` with the keystore adapter.

## Value types

All are frozen dataclasses with explicit field types:

| Type | Fields |
|------|--------|
| `Contact` | `id: int \| None`, `sync_id: str`, `full_name: str`, other profile fields `str`, `phones/emails/websites: tuple[str, ...]`, `photo: bytes \| None` |
| `ContactSummary` | `id: int`, `display_name: str`, `company: str` |
| `Connection` | `id: int`, `sync_id: str`, `first_id: int`, `second_id: int`, `relation: str`, `note: str`, `updated_at: str` |
| `EgoNetwork` | `center: ContactSummary`, `links: tuple[EgoLink, ...]`, `omitted_count: int` |
| `EgoLink` | `neighbor: ContactSummary`, `connection: Connection` |
| `ChainResult` | `contacts: tuple[ContactSummary, ...]`, `connections: tuple[Connection, ...]`, `alternative_count: int` |
| `SyncResult` | `added: int`, `updated: int`, `deleted: int`, `total_contacts: int`, `total_connections: int` |
| `CloudPreview` | `contacts_only_in_cloud: tuple[str, ...]`, `connections_only_in_cloud: tuple[str, ...]` (display names and relation summaries, for the confirmation dialog) |
| `RecoveryKey` | `text: str` (shown once to the user) |
| `DataKey` | opaque `bytes` wrapper |

## Errors

| Error | Raised when |
|-------|-------------|
| `ContactBookError` | Base class for all errors from this API |
| `ContactNotFound` | A contact ID does not exist |
| `ConnectionRejected(reason)` | Self-link, duplicate, or empty relation |
| `SyncError` | Store unreachable or remote document malformed |
| `WrongSecret` | Passphrase or recovery key does not unwrap the data key |
| `CloudIntegrityError` | Ciphertext failed authentication; the remote file is not overwritten |
| `UploadNotConfirmed(preview: CloudPreview)` | First upload from a plain-text cloud copy, without confirmation (FR-023) |
| `UnsupportedSyncVersion` | Remote document has an unknown version; not overwritten |

Errors are typed so the GUI maps them to messages without parsing strings.

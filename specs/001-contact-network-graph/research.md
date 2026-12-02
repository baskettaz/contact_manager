# Research: Contact Network Graph

Each decision states what was chosen, why, and what was rejected. R1 to R10 were decided in
revision 1. R3 and R5 changed in revision 2 (after `/speckit-analyze`). R11 to R13 are new.

## R1. Graph visualization technology

**Decision**: Native Qt rendering with `QGraphicsView` / `QGraphicsScene` inside PyQt6. Only the GUI
layer uses it.

**Rationale**: The required behavior is interactive (click to recenter, hover, labeled edges,
animation). Qt's scene graph provides hit-testing and animation natively, and it is already a
dependency. The view matches the rest of the window's theme.

**Alternatives considered**:
- **Matplotlib** embedded via `FigureCanvasQTAgg`: node picking and recentering need custom event
  code, and redrawing the figure on each click is slow and visually inconsistent. Rejected for
  interactive use. It remains an option for exported static images.
- **Seaborn**: a statistical plotting library. It does not draw node-link diagrams. Rejected.
- **networkx with Matplotlib**: adds a graph library and still needs the interaction code. Rejected
  for simplicity (Principle V).

## R2. Layout and shortest-path algorithms

**Decision**: Implemented in `core/graph.py`, pure Python, no graph library.
- **Ego layout**: the selected contact at the origin, direct neighbors on one circle sorted by
  display name, at most 50 neighbors chosen by `updated_at` descending (FR-018). The circle geometry is
  computed in core; the GUI only maps it to pixels.
- **Path search**: breadth-first search that records every predecessor at the shortest distance.
  Returns the shortest length, the number of shortest chains (FR-011), and one chain chosen
  deterministically (sorted by display name).

**Rationale**: BFS is linear in vertices plus edges and far exceeds the 500-contact target. Both
functions take plain data and return plain data, so they are testable by reading and reusable
without the GUI.

**Alternatives considered**: force-directed layout (non-deterministic, needs tuning); Dijkstra
(there are no weights, so BFS is equivalent and simpler); networkx (see R1).

## R3. Connection identity and cross-device de-duplication (revised)

**Decision**:
- Store two derived values per connection: `relation` (the text the user typed, trimmed) and
  `relation_key` (its normalized form). `relation_key` is computed by one function in
  `core/connections.py`: `" ".join(relation.split()).casefold()`. Python's `str.casefold` is used
  because the pure core does not have the SQLite `CASEFOLD` function, and both are Unicode-aware, so
  the two agree on every script.
- The database enforces `UNIQUE (first_contact_id, second_contact_id, relation_key)`. The connection's
  `sync_id` is the SHA-256 hex digest of `first_contact_sync_id + "|" + second_contact_sync_id + "|" +
  relation_key`, where the two contact sync IDs are in byte order.
- Changing a relation produces a new identity. The old identity is tombstoned in the same transaction.
  Editing only the note keeps the identity.

**Rationale**: Analysis finding I1 showed that a UNIQUE constraint on the raw relation let
"Colleague" and "colleague" coexist, while the identity hash collapsed them. Keying both the constraint
and the hash on `relation_key` makes FR-007 hold in both places. Using the same normalized key for
identity is what makes the same logical connection created on two devices merge into one record.

**Alternatives considered**: random UUID per connection (duplicates across devices); a UNIQUE on the raw
relation (the I1 inconsistency); database-side `lower()` (not Unicode-aware, rejected by constitution IV).

## R4. Sync conflict rule for edits and deletes

**Decision**: Reuse `merge.py` unchanged for contacts and for connections, separately. The newest
change (record update or tombstone) wins. A repair step drops any connection whose endpoint contact is
absent or tombstoned, so no dangling link survives.

**Rationale**: Matches spec clarification Q1 and FR-014. The repair makes FR-014 hold on every device.

**Alternatives considered**: cascading tombstones for each connection (more state, same outcome);
letting connections outlive their contact (violates FR-014).

## R5. Lost-update protection and write guard (revised)

**Decision**:
- Before writing, read the Drive file's `headRevisionId`. If it changed since the sync began,
  re-read, re-merge, and retry up to 3 times. Then raise `SyncError`.
- **Write guard (new)**: never overwrite the remote file when the remote content could not be
  authenticated or decrypted (wrong secret, integrity failure, unknown version). These cases raise
  `WrongSecret`, `CloudIntegrityError`, or `UnsupportedSyncVersion` before any write (analysis finding C1).

**Rationale**: Drive `files.update` replaces the whole file, so simultaneous syncs can overwrite each
other. The revision check narrows that race to the window between check and write, which is documented
as a residual risk. The write guard protects the only cloud copy from being replaced by data the app
cannot read.

**Alternatives considered**: last writer wins without checks (can drop another device's changes);
one file per device (complicates merging); locking (Drive has no lock).

## R6. Encryption design

**Decision** (unchanged from revision 1):
- Data key: 32 random bytes, generated once per user.
- Passphrase wrap: key derived with `hashlib.scrypt` (standard library, `n=2**17, r=8, p=1`, random
  16-byte salt stored in the envelope). The derived key encrypts the data key with AES-256-GCM.
- Recovery wrap: a 32-byte random recovery key, shown once at setup in grouped base32 text, encrypts
  the data key with AES-256-GCM.
- Payload: the sync JSON is encrypted with the data key, AES-256-GCM, with a fresh 96-bit nonce per
  encryption. Format and version are bound as associated data.
- Library: `cryptography` (`AESGCM`). `scrypt` is from the standard library.

**Rationale**: AES-GCM detects tampering. A separate data key lets the passphrase change without
re-encrypting the cloud document. The recovery key prevents permanent loss.

**Alternatives considered**: passphrase only (forgetting it loses the cloud copy); a key file in Drive
(violates "only the user holds the key"); Fernet (hides the nonce and wrap structure this design needs).

## R7. Where the unwrapped key lives on each device

**Decision**: After unlocking, the caller stores the `DataKey` with the keystore adapter
(`adapters/keystore.py`, `keyring`, service name `ContactManager`). The core never touches the OS
keystore. On a new device the user enters the passphrase once.

**Rationale**: Keeps the core free of OS access (FR-021) and avoids a plain key file.

**Alternatives considered**: prompt every launch (safest, poor usability); plain file in `%APPDATA%`
(readable by any process of the user).

## R8. Migration from the plaintext cloud document

**Decision**: On the first sync after this release, if the remote document is format version 1, the
user creates a passphrase in `gui/sync_setup_dialog.py`. The core reads the plaintext v1 document,
merges it with local data, and writes the encrypted v2 document to the same file. Before the write, the
core computes a `CloudPreview` (contacts and connections present in the cloud copy but not on this device,
`core/sync/migration.py`). Nothing is written until the user confirms that list (FR-023, `gui/upgrade_confirm_dialog.py`).

**Known residual risk**: Drive keeps prior revisions, so plaintext v1 content stays in version history
until those revisions are deleted. The setup dialog states this, and quickstart scenario 9 asks the user
to delete old revisions in the Drive web interface.

## R9. Backup and local-cloud port (requested, not in spec 001)

**Decision**: Not implemented in this plan. The `RemoteStore` protocol is the seam: the sync engine
depends only on `read()` and `write()`, so a local-folder store can be added as a new adapter with no
change to `core/sync/`. Backups belong to a separate feature, proposed as `002-encrypted-backup`.

**Rationale**: Those are new user-facing requirements with their own success criteria, so they go through
`/speckit-specify` rather than being added silently.

## R10. Visual design of the graph view

**Decision**: Rounded node cards with photo or initials. Curved edges with relation labels on a pill.
Accent ring for the selected node. Hover highlight. Recentering uses `QPropertyAnimation`. Colors come
from the active Qt palette so light and dark modes both work. All of this lives in `gui/graph_view.py`.

**Scope note**: The general redesign of the rest of the application is out of scope (spec assumptions).

## R11. Layering and the public entry point (new)

**Decision**: The domain lives in `contact_manager/core/`. It exposes one facade, `ContactBook`
(contracts/core-api.md). Vendor and OS code lives in `contact_manager/adapters/`. The GUI lives in
`contact_manager/gui/`. Dependencies point inward: GUI and adapters depend on core; core depends on
neither. SQLite is used directly inside `core/database.py` and `core/contacts.py`, without a
repository-interface layer.

**Rationale**: FR-021 requires the logic to be usable without the GUI, and FR-022 requires one documented
entry point. A facade over concrete modules meets both with the least machinery (Principle V). Plain
`sqlite3` is in the standard library, and the core is already tied to one database by design.

**Alternatives considered**:
- Full ports-and-adapters with a repository interface for every table: more code to maintain, with no
  second storage backend in sight. Rejected under Principle V.
- Separate installable distribution now: the clarification chose a package inside this repository.
  The layout keeps the option open without the packaging cost.
- Keeping the current GUI-held SQL: violates FR-021 and constitution VI.

## R12. Single deletion-tracking function (new)

**Decision**: One function, `record_deletion(conn, sync_id)`, in `core/sync/local.py`, records a tombstone
for any kind of record: contact or connection. The separate `record_connection_deletion` name from
revision 1 is dropped (analysis finding T1).

**Rationale**: One function, one rule. Every delete path calls the same thing, so no kind of record can
escape sync tracking (Principle IV).

## R13. Where sync unlock happens (new)

**Decision**: `ContactBook.create_sync_keys` and `ContactBook.unlock_sync` run the key derivation and
unwrapping in core. The caller stores the result with `adapters/keystore.py`. The GUI never sees the
raw key material beyond passing it through.

**Rationale**: Keeps key handling in one tested place in core, and keeps OS access out of core (R7).

## R14. Sync triggers and retry (new, from clarifications of 2026-12-02)

**Decision**:
- No periodic sync. A sync runs at startup (when sync is configured), on a manual Sync press, and once when
  the connection returns (FR-017).
- Failed syncs are retried automatically with a fixed backoff: 30 seconds, then 2 minutes, then 10 minutes,
  then stop. A success resets the schedule. The schedule is in `core/sync/retry.py` (pure). The GUI runs it
  with a single-shot `QTimer`, never a repeating one (FR-020).
- Connectivity: `QNetworkInformation.reachabilityChanged` in the GUI. If no backend is available on the
  platform, fall back to one sync when the window is activated after a failed sync.

**Rationale**: The user chose manual-only periodic behavior, which means cross-device freshness depends on
startup and manual syncs. One sync on reconnect keeps offline changes from waiting indefinitely (FR-017).
Retries only follow failures, so they cannot turn into periodic load.

**Alternatives considered**: periodic sync every 60 seconds (rejected by the user; SC-005 is amended to match);
retry with no limit (can hammer a failing service); sync on focus only (misses reconnects while the window is
open).

## Open decisions for the user

1. Approve the two new dependencies (`cryptography`, `keyring`) and the two-method key design (R6).
2. Approve moving contact persistence into `core/` (T0.4, T0.5). This is required by FR-021 and
   changes the existing GUI file substantially.
3. Confirm the split: backup and local-cloud port as feature 002 (R9).
4. Note: FR-021 is enforced by code review only, as chosen in the clarification. Reviewers are the only
   safeguard against a GUI import in core.

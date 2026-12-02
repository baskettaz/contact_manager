# Tasks: Contact Network Graph

**Input**: Design documents from `specs/001-contact-network-graph/` (revision 3)

**Prerequisites**: plan.md (required), spec.md (required), research.md, data-model.md,
contracts/core-api.md, contracts/sync-document-v2.md, quickstart.md

**Tests**: None. Constitution Principle I exempts automated tests at this stage, and the spec does not
request them. Verification is the manual scenario list in `quickstart.md`, run in Phase 8 (T056).

**Organization**: Tasks are grouped by user story (spec priorities). Phase 2 builds the GUI-free
`core/` package and its public `ContactBook` facade, which every story uses (FR-021, FR-022).

**Revision 3 changes**: tasks for the 2026-12-02 clarifications: sync on startup and once when the
connection returns (FR-017), no periodic sync, automatic retry of failed syncs (FR-020), the confirmation
before the first upload replaces the cloud copy (FR-023), and a blank relation defaults to "other".
Also fixes T010's missing dependency on the sync package move (analysis D1).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Different file from every other task in the same phase, and no dependency on an unfinished task.
- **[Story]**: User story label (US1 to US5). Setup, Foundational, and Polish tasks have no label.
- Constrained fields are cited as `(data-model.md: Entity.field)`. Each is cited by at least one task.

## Path Conventions

- `contact_manager/core/`: GUI-free, cloud-free domain logic and the public API. No PyQt6, no Google library.
- `contact_manager/adapters/`: Google Drive store and OS keystore. Implement the core's protocols.
- `contact_manager/gui/`: PyQt6 only. Calls `contact_manager.core` public names only.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Static checks and dependencies.

- [ ] T001 Narrow `[tool.ty.src] exclude` in `pyproject.toml` so `contact_manager/core/`,
  `contact_manager/adapters/`, and `contact_manager/gui/` are type checked. Fix or annotate the
  findings (plan T0.3, Principle I).
- [ ] T002 Add the runtime dependencies `cryptography` and `keyring` with `uv add cryptography keyring`.
  This updates `pyproject.toml` and `uv.lock`.
- [ ] T003 [P] Remove the empty template placeholders `contact_manager/cli/` and
  `contact_manager/containers/` (plan T0.6, Principle V). Keep `contact_manager/core/`.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: The GUI-free `core/` package, the single database layer, the connections schema, the
connection and contact persistence, the `ContactBook` facade, and the removal of GUI-held state.
Constitution III (migrations in `init_database`), IV (write-path tracking), and VI (separation) apply.

**CRITICAL**: No user story work can begin until this phase is complete.

- [ ] T004 Create the public core package: `contact_manager/core/__init__.py` (exports `ContactBook`,
  the value types, and the errors in contracts/core-api.md) and `contact_manager/core/errors.py`
  (`ContactBookError`, `ContactNotFound`, `ConnectionRejected` with `reason` set to `"self_link"` or
  `"duplicate"`, `SyncError`, `WrongSecret`, `CloudIntegrityError`, `UnsupportedSyncVersion`,
  `UploadNotConfirmed`). Every public name has a docstring (FR-022, Principle VI).
- [ ] T005 Create `contact_manager/core/models.py` with the frozen dataclasses from contracts/core-api.md:
  `Contact`, `ContactSummary`, `Connection`, `EgoNetwork`, `EgoLink`, `ChainResult`, `SyncResult`,
  `CloudPreview`, `RecoveryKey`, `DataKey`. Every field has an explicit type annotation.
- [ ] T006 Consolidate the database layer into `contact_manager/core/database.py`: one `get_connection`
  (registers `CASEFOLD`, sets `PRAGMA foreign_keys = ON`) and one `init_database`, moved from
  `contact_manager/gui/contact_book_app.py` (plan T0.1). Depends on T004.
- [ ] T007 Delete `contact_manager/db/generals.py` and the `contact_manager/db/` folder. Update every
  import to `contact_manager.core.database`. Depends on T006.
- [ ] T008 Add the `connections` table and its two indexes to `init_database` in
  `contact_manager/core/database.py`, using `CREATE ... IF NOT EXISTS`. Cite
  `(data-model.md: Connection.sync_id)` (NOT NULL UNIQUE), `(data-model.md: Connection.first_contact_id)`
  and `(data-model.md: Connection.second_contact_id)` (NOT NULL, foreign keys with ON DELETE CASCADE,
  CHECK `first_contact_id < second_contact_id`), `(data-model.md: Connection.relation)` (NOT NULL,
  non-empty CHECK), `(data-model.md: Connection.relation_key)` (NOT NULL, in the UNIQUE triple
  `(first_contact_id, second_contact_id, relation_key)`), `(data-model.md: Connection.note)`
  (NOT NULL DEFAULT `''`), and `(data-model.md: Connection.updated_at)` (NOT NULL). Depends on T006.
- [ ] T009 [P] Create `contact_manager/core/connections.py` with the predefined relations
  (`colleague`, `friend`, `introduced by`, `family`, `other`), the default relation `"other"`, the
  function `normalize_relation(relation: str) -> str` that returns `"other"` for a blank relation and
  otherwise the trimmed text, the function `relation_key(relation: str) -> str` returning
  `" ".join(relation.split()).casefold()` (`(data-model.md: Connection.relation_key)`; Python `str.casefold`
  is used because the pure core has no SQL `CASEFOLD`, and the docstring says so), and the function
  `connection_sync_id(first_contact_sync_id: str, second_contact_sync_id: str, relation_key: str) -> str`
  returning the SHA-256 hex digest of the three values joined by `|` (`(data-model.md: Connection.sync_id)`).
  A blank relation is accepted and defaults to `"other"` (`(data-model.md: Connection.relation)`).
  No SQL in this task. Depends on T004.
- [ ] T010 Move the sync package from `contact_manager/sync/` to `contact_manager/core/sync/`
  (`merge.py`, `local.py`, `service.py`) and create `contact_manager/core/sync/__init__.py` (plan T0.6).
  Update imports. Depends on T007.
- [ ] T011 Move the contact persistence out of the GUI into `contact_manager/core/contacts.py`: list,
  search (CASEFOLD, FR-012), get, save (with photo and phone, email, and website rows), and delete. Each
  save calls `touch_contact` in the same transaction. Each delete calls `record_deletion` before the
  `DELETE` (plan T0.4, Principle IV). Cites `(data-model.md: Contact.sync_id)` and
  `(data-model.md: Contact.updated_at)`. Depends on T006, T010.
- [ ] T012 Add `touch_connection(conn, connection_id)` to `contact_manager/core/sync/local.py`. It sets
  `updated_at` with `utc_now()`, in the caller's transaction. Reuse the existing `record_deletion` for
  connections, with no second deletion function (research R12). Cites
  `(data-model.md: Connection.updated_at)`. Depends on T010.
- [ ] T013 Implement the connection persistence in `contact_manager/core/connections.py`:
  `connections_of`, `add_connection`, `update_connection_note`, `change_connection_relation`,
  `remove_connection`. Every write runs in one transaction with the tracking call from T012 (touch for
  create and edit; `record_deletion` before any delete or re-key). Normalize the relation with
  `normalize_relation` (blank becomes `"other"`), compute `relation_key` and `sync_id`, and store the lower
  local ID as `first_contact_id`. Map `sqlite3.IntegrityError` to `ConnectionRejected`: a failed CHECK on
  `first_contact_id < second_contact_id` gives `"self_link"`, and a failed UNIQUE on
  `(first_contact_id, second_contact_id, relation_key)` gives `"duplicate"`. A relation edit tombstones the
  old identity and creates the new one in one transaction. Cites `(data-model.md: Connection.first_contact_id)`,
  `(data-model.md: Connection.second_contact_id)`, `(data-model.md: Connection.relation)` (stored trimmed;
  blank stored as `"other"`), `(data-model.md: Connection.relation_key)`, `(data-model.md: Connection.sync_id)`
  (recomputed on every create and re-key), `(data-model.md: Connection.note)`, and
  `(data-model.md: Connection.updated_at)`. Depends on T008, T009, T012.
- [ ] T014 Implement the facade in `contact_manager/core/book.py`: `ContactBook.open(database_path)`,
  `close()`, and the contact and connection methods from contracts/core-api.md delegating to `contacts.py`
  and `connections.py`. `open` takes an explicit path and holds no module-level state. Every public method
  has a docstring stating its side effects and raised errors (FR-022, Principle VI). Depends on T011, T013.
- [ ] T015 Remove the global `DB_PATH`, `switch_database`, and direct SQL from
  `contact_manager/gui/contact_book_app.py`. The window holds one `ContactBook` instance created at startup
  and calls only its methods (plan T0.5). Depends on T014.
- [ ] T016 Verify by hand that add, edit, delete, search, and existing sync still work after T006 to T015,
  using a scratch database (plan T0.2). Depends on T015.

**Checkpoint**: The core works without any GUI code loaded. The GUI calls only `ContactBook`. The existing
app still works.

---

## Phase 3: User Story 1 - See a Contact's Direct Connections as a Graph (Priority: P1)

**Goal**: Show one contact at the center with its direct connections around it, labeled by relation, with
click-to-recenter, an empty state, and a "show more" control for large networks.

**Independent Test**: With connections created through User Story 2, or seeded with `scripts/seed_network.py`,
open a contact's Network tab. The contact is centered, its neighbors surround it, each line shows its relation,
clicking a neighbor recenters the view, a contact with no connections shows the empty state, and a contact with
more than 50 connections shows "show more" (quickstart scenarios 1 and 11).

- [ ] T017 [P] [US1] Implement the ego layout in `contact_manager/core/graph.py`: a pure function that takes the
  center contact and its connections and returns the center, neighbors on one circle sorted by display name, at
  most `limit` neighbors ordered by `updated_at` descending, and the number omitted (FR-008, FR-018). No Qt and no
  SQL in this file.
- [ ] T018 [US1] Add `ContactBook.ego_network(contact_id, relation=None, limit=50)` in
  `contact_manager/core/book.py`, delegating to `graph.py` and `connections_of`. Depends on T017, T014.
- [ ] T019 [US1] Create `contact_manager/gui/graph_view.py`: a `QGraphicsView` and `QGraphicsScene` that draw an
  `EgoNetwork` (rounded node cards with photo or initials, curved edges with relation labels, an accent ring on
  the center). The file imports only `contact_manager.core` public names. Depends on T018.
- [ ] T020 [US1] Add click-to-recenter to `contact_manager/gui/graph_view.py`: selecting a neighbor animates to it
  with `QPropertyAnimation` and asks `ContactBook.ego_network` for its network (FR-009). Depends on T019.
- [ ] T021 [US1] Add the empty state to `contact_manager/gui/graph_view.py`: a contact with no connections shows
  only itself and a message explaining how to add a connection (acceptance scenario 3). Depends on T019.
- [ ] T022 [US1] Add the "show more" control to `contact_manager/gui/graph_view.py`, shown when
  `EgoNetwork.omitted_count` is greater than zero (FR-018). Depends on T019.
- [ ] T023 [US1] Add a "Network" tab to the contact detail panel in `contact_manager/gui/contact_book_app.py`.
  The tab shows the graph for the selected contact and refreshes it when the selection changes or a connection is
  saved or removed. The tab owns its refresh, so User Story 2 does not depend on the graph widget. Depends on T019, T015.

**Checkpoint**: User Story 1 works independently, using connections from User Story 2 or the seed script.

---

## Phase 4: User Story 2 - Record Connections Between Contacts (Priority: P1)

**Goal**: The user creates, edits, and removes connections from a contact's record. Self-links and duplicates are
refused. A blank relation is saved as "other".

**Independent Test**: Open contact A, add a connection to B with relation "colleague" and a note. It appears on both
records. Edit the note, change the relation to "friend", then remove it. Adding A to A is refused. Adding A-B "Friend"
after A-B "friend" is refused as a duplicate. Adding A-B with a blank relation saves it as "other" (quickstart
scenario 2).

- [ ] T024 [P] [US2] Create `contact_manager/gui/connection_dialog.py`: a relation selector with the predefined values
  and a custom text field, pre-selecting "other" when the field is blank, a note field, and OK and Cancel. A blank
  relation is saved as "other" (spec edge case). The dialog imports the predefined values from `contact_manager.core`.
  Cites `(data-model.md: Connection.relation)` (blank stored as "other") and `(data-model.md: Connection.note)`
  (optional, empty allowed).
- [ ] T025 [US2] Wire add, edit, and remove for connections into the contact record in
  `contact_manager/gui/contact_book_app.py`. Call `ContactBook.add_connection`, `update_connection_note`,
  `change_connection_relation`, and `remove_connection`. Map each `ConnectionRejected.reason` (`"self_link"`,
  `"duplicate"`) to its message. Show each contact's connections on its record (FR-005). Depends on T024, T015.

**Checkpoint**: User Story 2 works independently. Together with User Story 1 it is the MVP.

---

## Phase 5: User Story 3 - Find How Two Contacts Are Connected (Priority: P2)

**Goal**: Show the shortest chain of connections between two contacts, note when several chains of equal length
exist, and say so when none exists.

**Independent Test**: Connections A-B, B-C, C-D with no A-D link: the chain A, B, C, D is shown with labels. Add E
so that two shortest chains exist: the view notes it. An isolated contact gives "no connection found" (quickstart
scenario 3).

- [ ] T026 [US3] Implement `shortest_chains(adjacency, start_id, end_id)` in `contact_manager/core/graph.py`:
  breadth-first search that records every predecessor at the shortest distance, returns the shortest length, the
  number of shortest chains, and one chain chosen by sorted display name, or `None` when no chain exists (FR-010,
  FR-011). Pure function. Same file as T017, so it runs after it.
- [ ] T027 [US3] Add `ContactBook.shortest_chain(start_id, end_id)` in `contact_manager/core/book.py` returning
  `ChainResult | None`. Depends on T026, T014.
- [ ] T028 [US3] Create `contact_manager/gui/path_dialog.py`: two contact pickers, a Find button, the result drawn in
  `graph_view.py` in a linear layout with labeled links, a note when more than one chain of equal length exists, and
  "no connection found" otherwise. Depends on T027, T019.
- [ ] T029 [US3] Add a "How connected?" action in `contact_manager/gui/contact_book_app.py` that opens `path_dialog.py`.
  Depends on T028.

**Checkpoint**: User Story 3 works independently on top of User Stories 1 and 2.

---

## Phase 6: User Story 4 - Search Contacts and Focus the Graph (Priority: P2)

**Goal**: Find contacts by part of a name, regardless of case or script, and filter the graph by relation.

**Independent Test**: With at least 20 contacts and mixed relations, search "ANNA" and find "Anna", "anna", and "ANNA".
Search a Cyrillic fragment in both cases. Filter the graph to "colleague": only colleague links remain. Clear the filter:
all links return (quickstart scenario 4).

- [ ] T030 [US4] Add `filter_by_relation(connections, relation_key)` to `contact_manager/core/graph.py`: a pure function
  keeping only the connections of that relation and their endpoints (FR-013). Same file as T026, so it runs after it.
- [ ] T031 [US4] Create `contact_manager/gui/contact_search.py`: a search box with a result list, using
  `ContactBook.search_contacts` (CASEFOLD matching is in T011). Selecting a result opens that contact's Network tab.
  Depends on T011, T023.
- [ ] T032 [US4] Add the relation filter and its clear action to `contact_manager/gui/graph_view.py`, passing the
  choice to `ContactBook.ego_network(relation=...)` (FR-013). Depends on T030, T020.

**Checkpoint**: User Story 4 works independently on top of User Story 1.

---

## Phase 7: User Story 5 - Keep Connections in Sync Across Devices (Priority: P2)

**Goal**: Sync contacts and connections through the cloud, encrypted. Sync runs at startup, on a manual Sync press,
and once when the connection returns, with no periodic sync. Failed syncs are retried automatically. The first
upload after upgrading lists what it would remove and waits for confirmation (FR-023). Unsafe overwrites are refused.

**Independent Test**: Device 1 adds a connection and syncs. Device 2 starts or presses Sync and shows it within one
minute (SC-005). Device 2 removes it and syncs. Device 1 starts or presses Sync and no longer shows it. A failed sync
is retried without a pop-up. The first upgrade sync lists contacts that exist only in the cloud and waits for
confirmation. A wrong passphrase and a tampered file leave the cloud file unchanged (quickstart scenarios 5 to 8).

### Encryption (research R6, R7, R13)

- [ ] T033 [P] [US5] Create `contact_manager/core/sync/crypto.py`: scrypt key derivation (`n=2**17`, `r=8`, `p=1`),
  AES-256-GCM encrypt and decrypt with a fresh 96-bit nonce per call, wrapping and unwrapping of the data key for the
  passphrase and for the recovery key, and binding of `format` and `version` as associated data. Raise `WrongSecret`
  or `CloudIntegrityError` from `core/errors.py`. Follows contracts/sync-document-v2.md.
- [ ] T034 [P] [US5] Create `contact_manager/adapters/keystore.py`: read and write a `DataKey` with `keyring` under the
  service name `ContactManager`. Returns `None` when no key is stored (research R7). The only file that imports `keyring`.
- [ ] T035 [US5] Create `contact_manager/core/sync/encrypted_store.py`: a class implementing the `RemoteStore` protocol
  (`read()`, `write(document)`) that wraps an inner store and encrypts and decrypts documents with `crypto.py`.
  Depends on T033.
- [ ] T036 [US5] Add `ContactBook.create_sync_keys(passphrase)` and `ContactBook.unlock_sync(secret)` in
  `contact_manager/core/book.py`, returning `RecoveryKey` and `DataKey` (both in `models.py`). `unlock_sync` raises
  `WrongSecret` when the secret does not unwrap the data key. Depends on T033, T005, T014.

### Sync engine (contracts/sync-document-v2.md, research R3, R4, R5, R8)

- [ ] T037 [US5] Extend `export_state` and `apply_state` in `contact_manager/core/sync/local.py` to handle connections.
  Export each connection under its `sync_id`, with `first_contact_sync_id` and `second_contact_sync_id` in byte order,
  `relation`, `note`, and `updated_at`. On apply, recompute `relation_key` and `sync_id` from the record, and reject a
  record whose stored `sync_id` does not match. Cites `(data-model.md: Connection.sync_id)`,
  `(data-model.md: Connection.first_contact_id)` and `(data-model.md: Connection.second_contact_id)` (exported as contact
  sync IDs, never local IDs), `(data-model.md: Connection.relation_key)` (recomputed on apply), and
  `(data-model.md: Connection.relation)`. Depends on T013, T012.
- [ ] T038 [US5] Update `contact_manager/core/sync/service.py` to merge contacts and connections separately with the
  unchanged `merge.py`, then apply the referential repair: drop any connection whose endpoint contact is missing or
  tombstoned, before writing (research R4, FR-014). Apply contacts before connections. Depends on T037.
- [ ] T039 [US5] Update `contact_manager/core/sync/service.py` to read and write the version 2 document and to read a
  version 1 plaintext document for migration only (research R8). Add the write guard (research R5): raise `WrongSecret`,
  `CloudIntegrityError`, or `UnsupportedSyncVersion` before any write, and never overwrite a remote document that did not
  authenticate. Depends on T038, T035.
- [ ] T040 [US5] Create `contact_manager/adapters/google_drive.py` by moving the Google Drive adapter from
  `contact_manager/sync/drive.py` (plan T0.6). It implements `RemoteStore`. Add the revision guard (research R5): read
  `headRevisionId` before the read, compare it before the write, re-read and re-merge when it changed, and retry up to
  3 times before raising `SyncError`. Depends on T010.
- [ ] T041 [US5] Create `contact_manager/core/sync/migration.py` for FR-023: `preview_first_upload(remote_document,
  local_state) -> CloudPreview` lists every contact and connection present in the cloud copy but not on this device.
  Pure function. Depends on T039.
- [ ] T042 [US5] Add `ContactBook.sync(store, key, confirmed=False)` in `contact_manager/core/book.py` returning
  `SyncResult`. On the first upload from a version 1 document, it returns the `CloudPreview` and raises
  `UploadNotConfirmed` unless `confirmed` is `True`; it never replaces the cloud copy before confirmation (FR-023).
  Delegates to `core/sync/service.py`. Depends on T041, T039, T036.

### Retry and sync triggers (FR-017, FR-020, Clarifications)

- [ ] T043 [P] [US5] Create `contact_manager/core/sync/retry.py`: a pure function `next_retry_delay(attempt: int) -> float | None`
  returning the wait in seconds before retry number `attempt` (30 s, then 2 min, then 10 min, then `None` to stop).
  It schedules retries only after a failed sync and never schedules periodic sync (FR-020). No Qt, no I/O.
- [ ] T044 [US5] Create `contact_manager/gui/upgrade_confirm_dialog.py`: shows the names from `CloudPreview` (contacts
  and connections that exist only in the cloud) and requires an explicit confirm or cancel. Cancel leaves the cloud copy
  unchanged. Depends on T042.
- [ ] T045 [US5] Create `contact_manager/gui/sync_setup_dialog.py`: passphrase entry with confirmation, a one-time recovery
  key display with an "I saved it" confirmation, and an unlock dialog offering passphrase or recovery key. States that
  old Drive revisions contain plaintext (research R8). Calls `ContactBook.create_sync_keys` and `unlock_sync`, and stores
  the key with `adapters/keystore.py`. Depends on T036, T034.
- [ ] T046 [US5] Create `contact_manager/gui/sync_status.py`: a persistent indicator showing the last successful sync time
  and any current error. Failures never open a pop-up (FR-020). After a failed sync it schedules one retry at a time with a
  single-shot `QTimer` using `next_retry_delay` (T043), and stops when a sync succeeds. It never starts a repeating timer.
  Depends on T043, T042.
- [ ] T047 [US5] Trigger sync in `contact_manager/gui/contact_book_app.py` on startup (when sync is configured) and once
  when the connection returns. Use `QNetworkInformation.reachabilityChanged` for the reconnect event. If no backend is
  available on this platform, trigger one sync when the window is activated after a failed sync instead, and record the
  fallback in the task's commit message. Depends on T046.
- [ ] T048 [US5] Wire the Sync button in `contact_manager/gui/contact_book_app.py` to build `GoogleDriveStore` (T040) and
  `EncryptedStore` (T035), obtain the `DataKey` from the keystore, call `ContactBook.sync`, show `upgrade_confirm_dialog`
  when a `CloudPreview` is returned, and send results and errors to `sync_status.py`. Show `sync_setup_dialog` on first use.
  Depends on T040, T042, T044, T045, T046.
- [ ] T049 [US5] Show the offline notice in `contact_manager/gui/sync_status.py` while the connection is down: the network
  view, search, and path finding keep working, and the notice says that pending changes sync once the connection returns
  (FR-017). Depends on T046, T023, T029.

**Checkpoint**: Connections sync between devices at startup, on request, and when the connection returns. The cloud copy is
encrypted. The first upgrade upload waits for confirmation, failed syncs retry, and unsafe overwrites are refused.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: Static gates, the boundary check, the validation run, and committed files.

- [ ] T050 [P] Run `uv run ruff format --check .`, `uv run ruff check .`, and `uv run ty check .`. Fix every finding in
  the files this feature touched (constitution Principle I).
- [ ] T051 [P] Boundary review for FR-021 and FR-022: confirm nothing under `contact_manager/core/` imports PyQt6 or any
  Google module, that `gui/` and `adapters/` use only names exported from `contact_manager.core`, and that no SQL remains in
  `gui/`. Record the review in the PR description (code review is the enforcement, per the spec).
- [ ] T052 [P] Create `scripts/seed_network.py`: takes a database path, creates 500 contacts and about 1,500 connections
  through `ContactBook`, for quickstart scenario 11. Uses only the public core API.
- [ ] T053 Run the em-dash check on every file this feature created or changed and replace any em dash with a plain dash
  (constitution, Writing style). Runs after T050 so the two do not edit the same files at once.
- [ ] T054 Confirm `contact_manager/gui/contact_book.db` and `contact_manager/contact_book.db` are not modified by the manual
  runs. Use scratch databases only (quickstart prerequisites).
- [ ] T055 Update `specs/001-contact-network-graph/quickstart.md` scenarios 2, 5, 6, and 8 to match the clarifications: startup
  and manual sync, one sync on reconnect, retry without a pop-up, the first-upload confirmation (FR-023), and the default
  relation "other". Keep the timed step for SC-005.
- [ ] T056 Run every scenario in `specs/001-contact-network-graph/quickstart.md` (1 to 12) in the running app and record each
  result. Fix mismatches or record them as open items. Scenario 12 covers the GUI-free check.
- [ ] T057 Confirm the old layout is gone: `contact_manager/db/`, `contact_manager/network/`, `contact_manager/sync/`,
  `contact_manager/cli/`, and `contact_manager/containers/` no longer exist, and no import refers to them.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies.
- **Foundational (Phase 2)**: depends on Setup. Blocks all user stories.
- **User stories (Phases 3 to 7)**: depend on Foundational only. P1 stories first (US1 and US2, which do not depend on
  each other), then P2 (US3, US4, US5).
- **Polish (Phase 8)**: depends on the stories being complete.

### User Story Dependencies

- **US1 (P1)**: needs the facade and connection reads (Phase 2). Demonstrated with connections from US2 or the seed script.
- **US2 (P1)**: needs the facade and connection writes (Phase 2). Does not depend on the graph widget.
- **US3 (P2)**: needs the connections (US2) and the graph view (US1).
- **US4 (P2)**: needs the graph view (US1).
- **US5 (P2)**: needs Phase 2 only, so it can run in parallel with US1 to US4 once Phase 2 is complete.

### Within Each Story

- `core/` logic before the `gui/` code that uses it.
- `gui/` never imports SQL, `keyring`, or Google modules; it calls `ContactBook` and adapters.
- Crypto and key storage before the encrypted store, the encrypted store before the service, the service before the
  facade `sync`, and the facade before the confirmation dialog, the status indicator, and the Sync wiring.

### Parallel Opportunities

- Setup: T001, T002, and T003 are on different files.
- Foundational: T009 runs alongside T006 to T008 (different file).
- US1: T017 can start as soon as Phase 2 is complete.
- US2: T024 runs alongside T013.
- US5: T033, T034, and T043 run together.
- Polish: T050, T051, and T052 run together.

---

## Parallel Example: User Story 5 Start

```bash
# Different files, no dependency between them:
Task: "T033 Create contact_manager/core/sync/crypto.py (scrypt, AES-GCM, key wrapping)"
Task: "T034 Create contact_manager/adapters/keystore.py (keyring read and write)"
Task: "T043 Create contact_manager/core/sync/retry.py (pure retry schedule)"
```

---

## Implementation Strategy

### MVP (Recommended Scope)

User Story 1 and User Story 2 (both P1). Connections must be recordable (US2) for the graph (US1) to show anything.

1. Complete Phase 1 (Setup) and Phase 2 (Foundational). Complete T016 before continuing.
2. Complete Phase 3 (US1) and Phase 4 (US2).
3. Validate with quickstart scenarios 1, 2, and 11.
4. Stop here for a usable local version before cloud sync.

### Incremental Delivery

1. Setup and Foundational: the GUI-free core, the facade, and the schema.
2. US1 and US2: MVP above.
3. US3 (path) and US4 (search and filter).
4. US5 (encrypted sync, startup and reconnect triggers, retry, and first-upload confirmation). It changes the cloud format,
   so it comes last and is validated last (quickstart scenarios 5 to 9).
5. Polish: static gates, the boundary review, the quickstart update, and the full quickstart run.

### Scope Notes

- Backup and the local-cloud port are not in these tasks. They belong to the proposed feature `002-encrypted-backup`
  (research R9). A local-folder store would be a new file in `adapters/` implementing `RemoteStore`.
- The general visual redesign of the rest of the application is out of scope (spec assumptions).

---

## Notes

- [P] means a different file from the other tasks in the same phase and no dependency on an unfinished task.
- Each story phase ends with a checkpoint that can be validated by hand.
- No task creates a test file (constitution Principle I).
- Commit after each phase, not after each task.

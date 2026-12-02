# Implementation Plan: Contact Network Graph

**Branch**: `001-contact-network-graph` | **Date**: 2026-12-02 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-contact-network-graph/spec.md`

**Revision**: 3. Revision 2 was revised after `/speckit-analyze` (findings I1, C1, D1, P1, U1, T1, S1, V1, A1, N1)
and after the clarifications for FR-021 and FR-022 (GUI-free core with one public entry point).

## Summary

Add typed connections between contacts, a graph view centered on one contact, shortest-path search,
name search and relation filtering, and end-to-end encrypted sync of contacts and connections
through the existing Google Drive adapter.

The architecture is layered so the domain can be used without any GUI or cloud SDK:

- `contact_manager/core/` holds all contact, connection, graph, database, and sync logic. It imports
  neither PyQt6 nor Google libraries. Its single public entry point is the `ContactBook` facade
  (contracts/core-api.md).
- `contact_manager/adapters/` holds the Google Drive store and the OS keystore access. They implement
  the interfaces the core expects.
- `contact_manager/gui/` holds PyQt6 windows and dialogs only. They display results and call
  `ContactBook`.

Contact persistence currently lives inside `gui/contact_book_app.py` (saves at lines 1603 to 1686,
deletes at 1736 to 1760, a global `DB_PATH` at line 76). Moving it into `core/` is the first
prerequisite (tasks T0.4 and T0.5). It is an existing violation of constitution Principle VI.

## Technical Context

**Language/Version**: Python 3.12 minimum (`requires-python >=3.12`); CI and `just` recipes run 3.14.

**Primary Dependencies**: PyQt6 (GUI layer only, existing). google-api-python-client and
google-auth-oauthlib (Google Drive adapter only, existing). `cryptography` (new, core sync encryption:
AES-256-GCM). `keyring` (new, OS keystore adapter). No graph library, no Matplotlib, no Seaborn.

**Storage**: SQLite (`contact_book.db`), schema owned by `core/database.py`. Cloud copy: one
encrypted JSON document in Google Drive (format version 2, contracts/sync-document-v2.md).

**Testing**: No automated test files (constitution Principle I). Verification is the manual scenario
list in `quickstart.md`, including the GUI-free check (scenario 12).

**Target Platform**: Windows desktop (primary). Only `adapters/keystore.py` and
`adapters/google_drive.py` contain platform or vendor specifics.

**Project Type**: Single desktop application with a reusable core package.

**Performance Goals**: Path result within 10 s and name search within 1 s for 500 contacts (spec
SC-003, SC-007), verified by quickstart scenario 11. Graph view shows at most 50 direct connections
(FR-018).

**Constraints**: Offline-capable (FR-017). Sync runs at startup, on a manual Sync press, and once when the
connection returns; there is no periodic sync. Failed syncs retry with backoff, then stop (FR-017, FR-020, research R14).
The first upload from a plain-text cloud copy waits for the user to confirm what it would remove (FR-023). Cloud data unreadable without the passphrase or recovery
key (FR-019). No lost updates across devices (SC-006). Existing user databases upgrade in place
(constitution III). Core has no GUI or cloud imports (FR-021), enforced by code review.

**Scale/Scope**: Personal address book, up to about 500 contacts and 2,000 connections.

## Architecture

```text
            gui/  (PyQt6 only)
              │  calls only
              ▼
  core/ContactBook  ◀── public entry point (core/__init__.py)
   │   uses                       ▲ implements RemoteStore
   ▼                              │
  core/ (no Qt, no Google)     adapters/ (Google Drive, OS keystore)
   contacts, connections, graph,
   database, sync engine, crypto
```

**Dependency rules** (reviewers check these, per FR-021):
1. `gui` may import `core` and `adapters`. It MUST NOT contain SQL or sync logic.
2. `core` MUST NOT import `gui`, `adapters`, PyQt6, or any Google module.
3. `adapters` may import `core` (for types and protocols) but MUST NOT contain business rules.
4. Only `core/database.py` opens SQLite connections or runs schema statements.

## Constitution Check

*Gate: must pass before Phase 0. Re-checked after the Phase 1 design below.*

| Principle | Status | How this plan complies |
|-----------|--------|-------------------------|
| I. Quality Gates | PASS, with a required fix | `ruff format`, `ruff check`, and `ty` apply to all new packages. T0.3 narrows the `ty` exclusion that currently skips the application. |
| I. No tests | PASS | No test files. Verification is `quickstart.md`. |
| II. Reproduce before fix | N/A | Feature work. The migration and the move of contact persistence are verified by quickstart scenarios 2, 6, 9, and 12. |
| III. Idempotent migrations | PASS | The `connections` table and `relation_key` are created in `init_database` with `IF NOT EXISTS`. The cloud format change (v1 to v2) is a separate explicit step (research R8). |
| IV. Sync integrity | PASS | Every connection save calls `touch`, and every delete calls `record_deletion`, in the same transaction. `merge.py` stays pure. The sync engine has no GUI or cloud imports. Encryption is a store wrapper. |
| V. Simplicity | PASS, with justified complexity | No graph library, no plotting library, no ports-and-adapters framework for the database (research R11). Unfinished placeholders (`cli/`, `containers/`, `db/generals.py`) are removed (T0.1, T0.6). |
| VI. Maintainability | PASS after T0.4 and T0.5 | Current SQL in the GUI is an existing violation; T0.4 and T0.5 remove it. New code is typed, one responsibility per module, and documented at the public boundary. |
| FR-021 boundary | PASS, review-enforced | `core/` has no GUI or cloud imports. Enforcement is code review, as chosen in the clarification. |

**Gate result**: PASS. Complexity items are justified below.

## Project Structure

### Documentation (this feature)

```text
specs/001-contact-network-graph/
├── spec.md
├── plan.md                  # this file
├── research.md              # decisions R1 to R14
├── data-model.md            # entities, schema, sync identity
├── quickstart.md            # manual validation scenarios 1 to 12
├── contracts/
│   ├── core-api.md          # public API of contact_manager.core (FR-022)
│   └── sync-document-v2.md  # cloud document format
├── checklists/
│   └── requirements.md
└── tasks.md                 # regenerate with /speckit-tasks after this revision
```

### Source Code (repository root)

```text
contact_manager/
├── core/                              # GUI-free, cloud-free. Public entry point: __init__.py
│   ├── __init__.py                    # exports ContactBook, value types, errors
│   ├── book.py                        # ContactBook facade (orchestration only)
│   ├── models.py                      # frozen dataclasses: Contact, Connection, EgoNetwork, ...
│   ├── errors.py                      # ContactBookError and subclasses
│   ├── database.py                    # get_connection (CASEFOLD, foreign keys), init_database
│   ├── contacts.py                    # contact SQL: list, search, get, save, delete (moved from GUI)
│   ├── connections.py                 # connection SQL, relation_key, sync_id, write rules
│   ├── graph.py                       # pure: ego network, shortest chains, relation filter
│   └── sync/
│       ├── __init__.py
│       ├── merge.py                   # unchanged, pure
│       ├── local.py                   # export and apply state, touch and record_deletion
│       ├── service.py                 # sync engine: merge, repair, write guard, v1 migration
│       ├── crypto.py                  # scrypt, AES-256-GCM, key wrapping
│       ├── migration.py               # CloudPreview for the first upload (FR-023), pure
│       ├── retry.py                   # backoff schedule for failed syncs (R14), pure
│       └── encrypted_store.py         # RemoteStore wrapper that encrypts and decrypts
├── adapters/                          # vendor and OS specifics. Implements core protocols.
│   ├── __init__.py
│   ├── google_drive.py                # GoogleDriveStore (moved from sync/drive.py), revision guard
│   └── keystore.py                    # keyring read and write of DataKey (moved from sync/)
├── gui/                               # PyQt6 only
│   ├── contact_book_app.py            # wiring only: menus, actions, ContactBook instance
│   ├── graph_view.py                  # QGraphicsView graph
│   ├── connection_dialog.py
│   ├── path_dialog.py
│   ├── contact_search.py
│   ├── sync_setup_dialog.py
│   ├── upgrade_confirm_dialog.py      # lists cloud-only items before the first upload (FR-023)
│   └── sync_status.py                 # status, retry timer, reconnect trigger (R14)
└── __main__.py                        # entry point (existing, empty today)

REMOVED: db/ (moved to core/database.py), network/ (merged into core/), sync/ (moved to
core/sync/ and adapters/), cli/, containers/ (empty template placeholders), db/generals.py (stub duplicate).
```

**Structure Decision**: The reusable domain is `core/`. Vendor and OS code sits in `adapters/`. The
GUI is `gui/`. Each module has one responsibility, and the only public surface for logic is
`core/__init__.py`.

## Phase 0 Task List (prerequisites, before feature code)

- **T0.1** Consolidate the database layer into `core/database.py`: one `get_connection` (registers
  `CASEFOLD`, sets `PRAGMA foreign_keys = ON`) and one `init_database`, moved from the GUI file.
  Delete `db/generals.py` (stub duplicate). Constitution V and VI.
- **T0.2** Verify by hand that add, edit, delete, search, and sync still work after T0.1 (scratch database).
- **T0.3** Narrow `[tool.ty.src] exclude` in `pyproject.toml` so `contact_manager/` is type checked,
  fix or annotate findings, and add `cryptography` and `keyring` with `uv add`.
- **T0.4** Move contact persistence (list, search, get, save, delete, the photo and method rows) out of
  `gui/contact_book_app.py` into `core/contacts.py`. Constitution VI, FR-021.
- **T0.5** Introduce the `ContactBook` facade in `core/book.py`. Replace the global `DB_PATH` and
  `switch_database` with an explicit path passed to `ContactBook.open`. The GUI holds one instance.
- **T0.6** Move the sync package to `core/sync/`, the Google adapter to `adapters/google_drive.py`, and
  the keystore to `adapters/keystore.py`. Remove `cli/` and `containers/` (empty placeholders, Principle V).

## Phase 1 Design Summary

- Data model: `data-model.md` (connections keyed by a deterministic identity that uses a normalized relation key).
- Public API: `contracts/core-api.md` (the facade and its value types and errors).
- Cloud format: `contracts/sync-document-v2.md` (encrypted envelope, connection records, write guard).
- Validation: `quickstart.md`, scenarios 1 to 12. Scenarios 2, 5, 6, and 8 are updated for the clarifications by task T055.
- Sync triggers and retry: research R14. First-upload confirmation: research R8.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| New dependency `cryptography` | FR-019 requires authenticated encryption | The standard library has no AEAD cipher. A hand-written cipher is unsafe. |
| New dependency `keyring` | The passphrase should not be retyped on every launch, and the data key must not sit in a plain file | A plain key file in `%APPDATA%` is readable by any process running as the user. |
| Two unlock methods (passphrase and recovery key) | Losing the passphrase would otherwise make the cloud copy permanently unreadable | A passphrase-only design turns a forgotten passphrase into total cloud data loss. |
| `ContactBook` facade | FR-022 requires one documented public entry point, and the GUI must not reach into storage | Letting the GUI call the modules directly would repeat the current coupling. |
| `EncryptedStore` wrapper | Keeps the sync engine free of cryptography and reusable for a local-cloud store | Mixing crypto into the engine breaks the separation required by FR-021. |

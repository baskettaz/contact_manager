# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Project-wide agent rules live in `contact_manager/AGENTS.md` and apply here too:

@contact_manager/AGENTS.md

## Commands

The project uses `uv` and `just`. Most `just` recipes pin `--python=3.14`, while `.python-version` says 3.12.

- Install: `uv sync` (add `--all-groups` for docs and pyinstaller too)
- Run the app: `uv run python contact_manager/gui/contact_book_app.py` (`contact_manager/__main__.py` is empty, so `python -m contact_manager` does nothing)
- Full QA (format, lint, import sort, type check, tests): `just qa`
- Lint only (what CI runs): `uv run ruff format --check .` and `uv run ruff check .`
- Type check: `just ty`
- Tests: `just test`. Run a single test with `just test tests/test_x.py::test_name`, or use `just pdb ...` to drop into the debugger on failure. `tests/` is currently empty.
- Coverage: `just coverage` (writes its data and HTML to `docs/reports/`)
- Docs: `just docs-serve` / `just docs-build` (Zensical, config in `zensical.toml`)
- Qt resources: `just update-qt` regenerates `gui/resources.qrc` and compiles it with `pyrcc5`, which is not a project dependency and must be installed separately.

Recipes like `clean`, `build` and `docs-serve` use Unix tools (`rm`, `find`, `lsof`). On Windows they need Git Bash on PATH.

Note: `[tool.ty.src] exclude = ["*contact_manager*"]` in `pyproject.toml` excludes the whole package, so `ty check` does not actually check the application code.

## Architecture

The app is a single-window PyQt6 desktop app backed by SQLite. Almost everything is in `contact_manager/gui/contact_book_app.py`:

- **UI loading:** `contact_book.ui` (Qt Designer) is loaded at runtime with `loadUi` from the same directory, not compiled to Python. `ContactBookWindow` fetches widgets by `objectName` through `require_widget` / `require_layout`, which fail loudly if a name is missing. Renaming an object in the `.ui` file therefore means updating the Python lookups and the matching selectors in `GLOBAL_APP_STYLE`, the big objectName-keyed stylesheet at the top of the file.
- **Data access:** the window opens short-lived connections (`with closing(get_connection())`) right in its methods (`refresh_table`, `on_table_select`, `save_contact`, `delete_selected_contact`, ...). No repository or model layer exists yet.
- **Schema and migrations:** `init_database` creates the tables and migrates in place, idempotently, on every start. It adds missing columns, rebuilds `contact_methods` if its CHECK constraint predates `'email'`, and backfills `first_name`/`last_name` from `full_name` and `country` from `location`. New schema changes belong there and must be safe on existing user databases.
- **Tables:** `contacts` holds one row per person, with an optional `photo` BLOB resized to 512x512 or less. `contact_methods` holds `(contact_id, kind in phone/email/website, position, value)`. Every phone, email and website is a row here, ordered by `position`. The old single-value columns were migrated into this table and dropped by `init_database`, so never read or write them.
- **Search:** `get_connection` registers a `CASEFOLD` SQL function, used for case-insensitive search across Unicode (Cyrillic included). SQLite's own `LOWER`/`LIKE` only fold ASCII, so use `CASEFOLD` for any new search.
- **Database location:** the module-level global `DB_PATH` is set in `main()` from `QSettings` key `database/path` and reassigned by `switch_database`. Sample contacts (`BASE_CONTACTS`) are seeded only when the database is the default `contact_book.db` beside the app and is empty.

### Google Drive sync

`contact_manager/sync/` holds two-way sync, triggered by the **Sync** button (`sync_contacts_with_drive`).

- `merge.py` is pure logic: per `sync_id`, the newest change wins (record update or tombstone). No I/O.
- `local.py` reads and writes sync state in SQLite. Contacts have `sync_id` and `updated_at`, and deletions are recorded in `sync_tombstones`. `touch_contact` must run in the same transaction as every save, and `record_deletion` must run before every delete. Skipping either breaks sync silently.
- `service.py` is `sync_contacts(conn, store)`. It has no Qt or Google imports and takes any store with `read()`/`write()`.
- `drive.py` is the Google adapter. It uses the `drive.file` scope and a visible "Contact Manager" folder. Credentials are read from `%APPDATA%\ContactManager\google_client.json`, and the token is saved beside it. Neither file belongs in the repo.
- The app runs as a script, so `contact_book_app.py` adds the project root to `sys.path` before importing `contact_manager.sync`.

### In-progress refactor

`contact_manager/db/generals.py` is an unfinished extraction of the DB layer out of the GUI file. It duplicates `get_connection`, `init_database`, `split_*` and `BASE_CONTACTS`, and its CRUD functions are `pass` stubs. The GUI does not import it yet. In this module `get_connection(path)` takes a path argument but `db_connection()` and `init_database()` call it without one, so it would fail as written. When continuing the refactor, keep the GUI copy and this module in sync, or switch the GUI over and delete the duplicates.

`cli/`, `core/` and `containers/` are empty placeholders from the cookiecutter template.

## Gotchas

- `contact_book.db` files are committed in both `contact_manager/` and `contact_manager/gui/`. The app uses the one beside `contact_book_app.py`. Avoid committing accidental changes to them.
- `contact_manager/SSD_contact book.md` is the product/spec document that the seed data comes from.

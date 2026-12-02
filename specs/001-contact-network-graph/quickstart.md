# Quickstart: Contact Network Graph

Manual validation for this feature. Per constitution Principle I, no automated test files are
added; each scenario is run in the running application and its result is recorded.

## Prerequisites

- Windows, Python per `.python-version` (3.12), `uv` and `just` installed.
- Install dependencies: `uv sync --all-groups`.
- Run the app: `uv run python contact_manager/gui/contact_book_app.py`.
- Use a scratch database, not the committed `contact_book.db`: choose **Database > Open** and select
  a new file, so the committed files stay unchanged.
- For sync scenarios: a Google account and the OAuth client set up as described in
  `contact_manager/adapters/google_drive.py`, and a second device or a second app instance with its own
  scratch database.
- Static gates before any manual run: `uv run ruff format --check .`, `uv run ruff check .`,
  `uv run ty check .`.

## Scenarios

### 1. Network view of a contact (spec US1)

1. Create contacts A, B, C, D.
2. Connect A-B ("colleague"), A-C ("friend"), A-D ("introduced by").
3. Open A's network view.
   - **Expected**: A in the center; B, C, D around it; each line labeled with its relation.
4. Click C.
   - **Expected**: the view recenters on C, with its own neighbors (A and any others).
5. Open a contact with no connections.
   - **Expected**: only that contact, with a message explaining how to add a connection.

### 2. Recording connections (spec US2)

1. Add a connection A-B with relation "colleague" and a note.
   - **Expected**: it appears in both A's and B's records.
2. Edit the note only.
   - **Expected**: the note changes on both records.
3. Edit the relation to "friend".
   - **Expected**: the connection shows "friend" on both records; "colleague" is gone.
4. Try to connect A to A.
   - **Expected**: refused with a clear message; nothing is created.
5. Try to add A-B "friend" again.
   - **Expected**: refused as a duplicate.
6. Remove the connection.
   - **Expected**: gone from both records and from the graph.

### 3. Shortest path (spec US3)

1. Create connections A-B, B-C, C-D. No link between A and D.
2. Ask for the connection between A and D.
   - **Expected**: the chain A, B, C, D with each link labeled.
3. Create a second route A-E-D so two shortest chains exist.
   - **Expected**: a note that another chain of the same length exists.
4. Ask for the connection between A and an isolated contact F.
   - **Expected**: "no connection found"; both contacts shown without links.

### 4. Search and filter (spec US4)

1. Search "ANNA" when names contain "Anna", "anna", and "ANNA".
   - **Expected**: all three listed.
2. Search a Cyrillic name fragment in lowercase and uppercase.
   - **Expected**: matches regardless of case.
3. Filter the graph to "colleague".
   - **Expected**: only colleague links remain. Clear the filter; all links return.

### 5. Sync across devices (spec US5)

1. Device 1: add connection A-B, sync.
2. Device 2: sync.
   - **Expected**: the connection appears on device 2 in the graph.
3. Device 2: remove the connection, sync. Device 1: sync.
   - **Expected**: removed on device 1.
4. Devices 1 and 2 both offline: device 1 edits the note, device 2 deletes the connection. Restore
   connectivity; device 1 syncs first, then device 2.
   - **Expected**: the more recent change is kept on both devices; no other connection is lost.

### 6. Consistency and integrity

1. Delete contact A, which has connections.
   - **Expected**: its connections disappear from B's and C's records and from the graph.
2. Sync to device 2.
   - **Expected**: the same removal on device 2, with no dangling link shown.
3. Start two syncs at nearly the same time from two devices with different new contacts.
   - **Expected**: both devices end up with both new contacts after one more sync each. No contact is
     missing on either device.

### 7. Encryption (spec FR-019)

1. Sync with a passphrase set.
2. Open the cloud file in the Drive web interface.
   - **Expected**: JSON with `"format"`, `"version": 2`, and `"ciphertext"` fields only. No contact
     name, email, or connection text is readable.
3. On a new device (no keyring entry), sync and enter the wrong passphrase.
   - **Expected**: refused with "The passphrase does not match"; the file is unchanged.
4. Enter the correct passphrase.
   - **Expected**: sync succeeds and the contacts appear.
5. Recovery: on a new device, choose "use recovery key" and enter the recovery key from setup.
   - **Expected**: sync succeeds.
6. Integrity: edit the cloud file by hand so one ciphertext character changes, then sync.
   - **Expected**: the sync fails with "The sync file failed its integrity check". The file is not
     overwritten (its content is unchanged after the failed sync).

### 8. Offline behavior (spec FR-017, FR-020)

1. Disconnect the network. Open the network view and the path search.
   - **Expected**: both work from local data, with a notice that changes will sync later.
2. Add a connection while offline. Reconnect.
   - **Expected**: the status indicator shows the last successful sync time after sync completes.
3. Force a sync failure (disable the network during sync).
   - **Expected**: no pop-up; the indicator shows the error and a retry happens automatically.

### 9. Upgrade from the current release (constitution III, research R8)

1. Start with a copy of an existing database that has contacts but no `connections` table, and a
   version 1 plaintext cloud file.
2. Start the new build.
   - **Expected**: the app starts; the `connections` table is created; all contacts are present.
3. Run the first sync. Create a passphrase and save the recovery key.
   - **Expected**: the cloud file becomes version 2 with no readable contact text.
4. **Manual step**: open Drive, find the file's version history, and delete the old plaintext
   revisions. Confirm the old revisions no longer appear.
5. Restart the app and sync again.
   - **Expected**: no data change; no prompt for the passphrase, because the key is in the keyring.

### 10. Visual check (spec SC-004, research R10)

1. Open the network view at 100% and at a larger window size.
   - **Expected**: labels do not overlap at 50 connections; text is legible; node cards align to a
     consistent grid.
2. Switch Windows between light and dark app mode.
   - **Expected**: the graph follows the mode with no unreadable text or invisible lines.
3. Look at the graph with a photo-less contact and a photo contact.
   - **Expected**: initials appear where there is no photo; the photo is cropped to a circle.

### 11. Performance at 500 contacts (spec SC-003, SC-007)

1. Use a scratch database. Seed it with 500 contacts and about 1,500 connections. Any seeding method
   the developer chooses is acceptable; record which one was used.
2. Ask for the connection between two contacts that are far apart in the network.
   - **Expected**: the chain appears within 10 seconds.
3. Type part of a name in the search box.
   - **Expected**: matching results appear within 1 second.
4. Open a contact with more than 50 connections.
   - **Expected**: 50 connections are shown and a "show more" control reveals the rest.

### 12. GUI-free core (spec FR-021, FR-022)

Run this from the repository root, in a shell with the project environment active:

```powershell
uv run python -c "import sys; import contact_manager.core as core; print([m for m in sys.modules if m.startswith(('PyQt6', 'googleapiclient', 'google_auth'))])"
```

- **Expected**: the printed list is empty. Importing the core loads no GUI or cloud SDK modules.
- Then, with a scratch database, run this script to use the core without any window:

```powershell
uv run python -c "from pathlib import Path; from contact_manager.core import ContactBook; book = ContactBook.open(Path('scratch.db')); print(book.list_contacts())"
```

- **Expected**: the call succeeds and prints a list, with no window opened.
- This check is manual. It is not added to CI, per the clarification recorded in the spec.

## Done when

- Every scenario above has been run and its expected result observed.
- Any mismatch is either fixed or recorded as an open item before merge.
- `ruff format --check`, `ruff check`, and `ty check` pass.

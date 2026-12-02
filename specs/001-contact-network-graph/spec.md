# Feature Specification: Contact Network Graph

**Feature Branch**: `001-contact-network-graph` (directory name; no git branch created)

**Created**: 2026-12-02

**Status**: Draft

**Input**: User description: "Make the contact book a network of contacts. Connections between contacts should be recorded and visible as a graph, so the user can see how contacts relate to each other, find possible paths between two contacts, and keep this network synchronized through the cloud so it is available on all of the user's devices."

## Clarifications

### Session 2026-12-02

- Q: When one device edits a connection and another device deletes it before syncing, which change should win? → A: C - Whichever change happened more recently wins, the same rule used for edit-versus-edit.
- Q: Should the connection data stored in the cloud be encrypted so that the cloud provider cannot read it? → A: C - Contact and connection data are encrypted before upload, with a key only the user holds.
- Q: When a user asks how two contacts are connected, should the search consider all relationship types, or only the types the user picks? → A: A - Search across all relationship types by default.
- Q: When a cloud sync fails, how should the user find out? → A: A - A persistent sync status indicator shows the last successful sync time; failures retry quietly without pop-ups.
- Q: Should the network graph be fully usable with the keyboard alone, including selecting contacts and moving between them? → A: C - No accessibility requirement for this release.
- Q: Which parts of the application must work with no GUI toolkit (PyQt6) loaded at all, so they can be reused outside this app? → A: A - Everything except windows and dialogs: contacts, connections, graph logic, sync, and encryption.
- Q: When this version first syncs, what should happen to contact data already stored in the cloud as plain text? → A: B - Replace the cloud copy with a fresh encrypted copy from this device, after the app warns about contacts that would be removed and the user confirms.
- Q: How often should the app sync automatically while it is open? → A: C - Only on startup or when the user presses Sync. Failed syncs are retried automatically (FR-020); this does not add periodic sync. SC-005 is amended to match.
- Q: When the internet connection comes back, should pending changes sync automatically? → A: A - Sync once automatically when the connection returns; there is no periodic sync (FR-017).
- Q: When someone creates a connection and leaves the relation blank, should the app refuse, or fill in a default label? → A: C - The relation defaults to "other" when left blank.
- Q: How should the rule that the logic must not import the GUI toolkit be enforced? → A: B - Code review only, with no automated import check.
- Q: What form should the reusable core take so it can be used outside this app? → A: A - A package inside this repository, with one documented public entry point.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See a Contact's Direct Connections as a Graph (Priority: P1)

The user opens a contact and sees a visual graph: the chosen contact in the center, with every directly connected contact around it. Each line is labeled with the relationship type (for example "colleague", "friend", "introduced by"). The user can select any surrounding contact to recenter the graph on that person.

**Why this priority**: This is the core value of the feature. A visual view of one person's network is the smallest slice that delivers the user's main request and is useful on its own.

**Independent Test**: Create one contact with three connections to other contacts. Open that contact's graph view. Confirm that the contact is at the center, that all three connected contacts appear around it, and that each line shows its relationship label.

**Acceptance Scenarios**:

1. **Given** a contact with three recorded connections, **When** the user opens that contact's network view, **Then** the contact appears at the center and all three connected contacts appear directly around it, each linked by a line labeled with its relationship type.
2. **Given** the network view is open, **When** the user selects a connected contact, **Then** the view recenters on that contact and shows its own direct connections.
3. **Given** a contact with no connections, **When** the user opens its network view, **Then** the view shows only that contact and a message explaining how to add a connection.

---

### User Story 2 - Record Connections Between Contacts (Priority: P1)

The user links two contacts by choosing a relationship type and, optionally, adding a short note. The user can view, edit, and remove a connection from either contact's record.

**Why this priority**: The graph is empty without recorded connections. Connection recording is required for Story 1 and for all later stories, so it is delivered in the same first release.

**Independent Test**: Open contact A, add a connection to contact B with the type "colleague" and a note. Confirm the connection appears on both A's and B's records. Edit the type, then remove the connection, and confirm it disappears from both records.

**Acceptance Scenarios**:

1. **Given** two existing contacts A and B with no connection between them, **When** the user adds a connection from A to B with a relationship type, **Then** the connection appears on both A's and B's records with that type.
2. **Given** a connection between A and B, **When** the user edits its relationship type or note, **Then** the change is visible from both A and B.
3. **Given** a connection between A and B, **When** the user removes it, **Then** neither A nor B shows the connection any longer, and the graph no longer shows it.
4. **Given** the user tries to connect a contact to itself, **When** the user submits the connection, **Then** the system refuses it with a clear message and no connection is created.
5. **Given** a connection between A and B already exists, **When** the user tries to add another connection between the same two contacts with the same relationship type, **Then** the system refuses the duplicate and explains that the connection already exists.

---

### User Story 3 - Find How Two Contacts Are Connected (Priority: P2)

The user chooses two contacts and the system shows the shortest chain of connections between them, drawn as a graph. If no chain exists, the system says so.

**Why this priority**: This answers the user's question "how could these two people be connected?", which goes beyond viewing one contact's neighborhood. It depends on the connections recorded in Story 2.

**Independent Test**: Create connections A-B, B-C, and C-D, with no direct link between A and D. Ask for the path between A and D. Confirm that the graph shows A, B, C, D in order with the three connections between them. Then ask for the path between A and an unconnected contact E and confirm the "no connection found" message.

**Acceptance Scenarios**:

1. **Given** a chain of connections A-B-C-D, **When** the user asks how A and D are connected, **Then** the graph shows the chain A, B, C, D with each link labeled.
2. **Given** several chains of equal length connect two contacts, **When** the user asks for their connection, **Then** the graph shows one shortest chain and indicates that other chains of the same length exist.
3. **Given** two contacts with no chain of connections between them, **When** the user asks how they are connected, **Then** the system states that no connection was found and shows both contacts without links.

---

### User Story 4 - Search Contacts and Focus the Graph (Priority: P2)

The user types part of a contact's name into a search box and selects a match to open its network view. The user can also filter the graph by relationship type, so that only, for example, "colleague" links are shown.

**Why this priority**: Finding a contact quickly is required to use the graph in large networks. Filtering keeps large graphs readable.

**Independent Test**: With at least 20 contacts and mixed relationship types, search for a partial name and confirm the matching contacts are listed. Open one, then apply the filter "colleague" and confirm only colleague links remain.

**Acceptance Scenarios**:

1. **Given** contacts whose names include the letters "anna" in different letter cases, **When** the user searches for "ANNA", **Then** all matching contacts are listed regardless of letter case.
2. **Given** a graph with links of several relationship types, **When** the user filters by one type, **Then** only links of that type and their contacts are shown.
3. **Given** a filter is active, **When** the user clears it, **Then** all links are shown again.

---

### User Story 5 - Keep Connections in Sync Across Devices (Priority: P2)

Connections are included in the cloud sync the user already relies on for contacts. A connection added on one device appears on the user's other devices after they sync. If a connection is changed on two devices before syncing, the most recent change wins, as it does for contacts.

**Why this priority**: The user has stated that access from anywhere is very important. Connections are only useful if they are as available as the contacts they link.

**Independent Test**: On device 1, add a connection between A and B and sync. On device 2, sync and confirm the connection appears in the graph. Then remove the connection on device 2 and sync, and confirm device 1 no longer shows it after its next sync.

**Acceptance Scenarios**:

1. **Given** a connection added on device 1, **When** device 2 completes a sync, **Then** the connection appears on device 2 in both contacts' records and in the graph.
2. **Given** a connection removed on one device, **When** the other device syncs, **Then** the connection is removed there as well.
3. **Given** the same connection was edited on two devices before either synced, **When** both devices sync, **Then** the later edit is kept on both devices and no other connection is lost.
4. **Given** a connection was edited on one device and deleted on the other before either synced, **When** both devices sync, **Then** the more recent of the two changes is kept on both devices, and no other connection is lost.

---

### Edge Cases

- What happens when a contact that has connections is deleted? Its connections are removed from the other contacts' records and from the graph, and the removal is synchronized.
- What happens when the network is large (for example, a contact with more than 50 direct connections)? The graph shows the 50 most recently changed connections, and the rest are reachable through a "show more" action or by the filter (see FR-018).
- How does the system handle a connection whose other contact is deleted on another device before sync? The connection is removed when that deletion syncs; the user is not shown a broken link.
- What happens when a user opens the network view while offline? The view works from the locally stored network and shows a notice that changes will sync when the connection is restored.
- What happens when a relationship type is left blank? The system uses "other" as the relation (see Clarifications).
- What happens when a path search is run between two contacts in a very large network? The search completes with a result or a "no connection found" message, and the user is never shown a blank screen.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Users MUST be able to create a connection between two different contacts, choosing a relationship type from a predefined list or entering a custom label.
- **FR-002**: Users MUST be able to add an optional short note to a connection.
- **FR-003**: Users MUST be able to edit the relationship type and note of an existing connection.
- **FR-004**: Users MUST be able to remove a connection.
- **FR-005**: The system MUST show each connection on the records of both contacts it links.
- **FR-006**: The system MUST prevent a contact from being connected to itself.
- **FR-007**: The system MUST prevent a second connection with the same two contacts and the same relationship type.
- **FR-008**: The system MUST display a graph of a selected contact's direct connections, with the selected contact at the center and each relationship labeled on its line.
- **FR-009**: Users MUST be able to select a contact in the graph to recenter the graph on that contact.
- **FR-010**: The system MUST find and display the shortest chain of connections between two selected contacts, considering all relationship types by default, or state that none exists.
- **FR-011**: The system MUST indicate when more than one chain of the same shortest length exists.
- **FR-012**: Users MUST be able to search contacts by part of a name, matching regardless of letter case or script (including non-Latin alphabets).
- **FR-013**: Users MUST be able to filter the graph by relationship type and clear the filter.
- **FR-014**: The system MUST remove all connections of a contact when that contact is deleted.
- **FR-015**: Connections MUST be included in the cloud sync that the application already performs for contacts, so that a change made on one device is available on the user's other devices after both have synced.
- **FR-016**: When the same connection is changed on two devices before syncing, including when one device edits it and the other deletes it, the system MUST keep the most recent change and MUST NOT lose any other connection.
- **FR-017**: The system MUST keep the network view and the stored connections usable when the device is offline, and MUST sync pending changes once when connectivity returns. No periodic sync is performed (see Clarifications).
- **FR-018**: For a contact with more than 50 direct connections, the network view MUST show the 50 most recently changed connections and MUST offer a way to reach the rest.
- **FR-019**: All contact and connection data MUST be encrypted before it is sent to the cloud, using a key that only the user holds. The cloud provider MUST NOT be able to read contact names, details, or connections from the stored data.
- **FR-020**: The application MUST show a persistent sync status indicator that displays the time of the last successful sync. A failed sync MUST be retried automatically without interrupting the user with a pop-up.
- **FR-021**: All contact, connection, graph, sync, and encryption logic MUST be usable without importing any GUI toolkit module. The windows and dialogs are the only code allowed to import the GUI toolkit, and they MUST only display results and forward user actions to that logic.
- **FR-022**: The GUI-free logic MUST be available through one documented public entry point, so other code can use it without the application's windows. It MUST be separable into its own distribution later without changing its code.
- **FR-023**: On the first sync after upgrading from the plain-text cloud format, the application MUST list every contact and connection that exists in the cloud copy but not on this device, and MUST NOT replace the cloud copy until the user confirms that list.

### Key Entities *(include if feature involves data)*

- **Contact**: A person in the user's address book. Already exists. Has a set of connections.
- **Connection**: A link between exactly two different contacts. Has a relationship type (predefined or custom), an optional note, and the time it was last changed. A connection is shared by both contacts it links; it is not stored twice in a way that can diverge.
- **Relationship Type**: A named kind of link such as "colleague", "friend", or "introduced by", plus any custom labels the user creates.
- **Network**: The set of all contacts and connections, viewed as a graph. Not stored separately; derived from contacts and connections.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A user can record a connection between two contacts in under 30 seconds.
- **SC-002**: For a contact with up to 50 direct connections, the user can see all of them in one graph view without scrolling or zooming to find them.
- **SC-003**: A user can find and display the connection path between two contacts in a network of 500 contacts within 10 seconds of asking.
- **SC-004**: 90% of users can correctly answer "how are these two people connected?" using the graph on their first attempt, without help.
- **SC-005**: A connection added or removed on one device appears on the user's other device within one minute of that other device starting the app or pressing Sync, once the first device has synced.
- **SC-006**: No connection is lost when the same connection is edited on two devices before syncing, across all tested conflict cases.
- **SC-007**: Searching for a contact by part of its name returns matching results within 1 second for a network of 500 contacts.

## Assumptions

- Connections are created manually by the user. The system does not infer connections automatically from contact data in this feature.
- A connection is undirected by default: "A is a colleague of B" and "B is a colleague of A" are the same connection. Directed relationships (such as "parent of") are out of scope for this release; the relationship label carries the meaning.
- Each contact can have any number of connections, and two contacts can have more than one connection only if their relationship types differ.
- The graph is for personal use by the owner of the address book; sharing a network view with other people is out of scope.
- The existing cloud sync (two-way, with the most recent change winning) is reused for connections. Its sync interval and conflict behavior are not redefined here.
- The broader professionalization of the application (visual redesign, general UI cleanup, new contact fields) is out of scope and will be specified separately.
- On the first sync after upgrading, the plain-text cloud copy is replaced by an encrypted copy made from this device, after the user confirms (FR-023). Existing local contacts are not otherwise changed by this feature.
- Dependency: the existing contact records and the existing cloud sync must be working for connections to be stored and synchronized.
- FR-021 is enforced by code review only. No automated import check is required in CI. Reviewers
  are responsible for rejecting any change that imports the GUI toolkit into logic modules.
- No keyboard-only or screen-reader requirement applies to the graph in this release. This is a deliberate deferral, to be revisited in a later amendment.
- Encryption (FR-019) applies to existing contact data as well, so the existing cloud sync must be updated to encrypt contacts too. Losing the user's key makes the cloud copy unreadable; how the key is backed up or recovered is not decided in this specification and must be decided during planning.

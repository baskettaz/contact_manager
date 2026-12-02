# Contact Manager Constitution
<!-- A single-window PyQt6 + SQLite desktop contact book with two-way Google Drive sync. -->

## Core Principles

### I. Quality Gates Are Non-Negotiable

Every change MUST pass the static quality gates before it is considered done: `ruff format`,
`ruff check`, and type checking with `ty`. Formatting, lint, and type checking are what CI enforces
(`uv run ruff format --check .` and `uv run ruff check .`), so a change that fails either is not
mergeable. When you encounter a pre-existing lint failure, you MUST fix it even if it is unrelated
to your task, rather than stepping around it.

Testing is out of scope at this stage of the project: the project owner does not want automated
tests written or maintained yet. No test files MUST be added, and test suites (`just test`,
`just coverage`) are not a completion gate. Correctness is verified by reproducing behavior in the
running app (see Principle II). This exemption remains in force until the project owner lifts it
through an amendment.

Rationale: This is a vibe-coded codebase where most logic lives in one large GUI module; static
gates are the cheap, consistent guard the project keeps, and the owner has chosen to defer test
authoring while the design is still moving.

### II. Reproduce Before You Fix

Bug fixes MUST start by reproducing the defect end-to-end, as close as possible to how a real user
would hit it, before any fix is written. While automated tests are out of scope (Principle I),
this reproduction is performed manually in the running app. The reproduction defines "fixed": the
change is complete only when that same path no longer fails. Fixing a symptom without first observing the real failure
is prohibited.

Rationale: The app's behavior spans Qt widgets, SQLite migrations, and Drive sync; guessing at a
cause without reproducing it routinely patches the wrong layer and leaves the real bug live.

### III. Safe, Idempotent Database Migrations

All schema evolution MUST happen inside `init_database`, run on every startup, and MUST be
idempotent and safe on existing user databases. Migrations add missing columns, rebuild constraints,
and backfill data without destroying rows a user already has. The normalized model is authoritative:
contact methods live as `(contact_id, kind, position, value)` rows in `contact_methods`, and the
old single-value columns that were migrated out and dropped MUST never be read or written again.

Rationale: Users hold their own local databases that upgrade in place; a migration that assumes a
fresh schema or a non-idempotent step can silently corrupt or erase real contact data.

### IV. Sync Integrity By Construction

Two-way Google Drive sync MUST preserve its invariants in code, not by convention. `touch_contact`
MUST run in the same transaction as every save, and `record_deletion` MUST run before every delete,
so no change escapes sync tracking. Merge logic (`merge.py`) stays pure and I/O-free, and the sync
service (`service.py`) MUST remain free of Qt and Google imports, operating on any store exposing
`read()`/`write()`. Case-insensitive search across Unicode MUST use the `CASEFOLD` SQL function, not
SQLite `LOWER`/`LIKE`.

Rationale: Sync failures are silent and data-losing; enforcing these invariants at the point of
every write, and keeping the merge and service layers free of side effects, keeps sync testable and
trustworthy.

### V. Simplicity And Long-Term Maintainability

Technical decisions MUST favor quality, simplicity, robustness, and long-term maintainability over
development speed or short-term cost. For one-off or infrequent work, start with the simplest direct
end-to-end path; do not add wrappers, control planes, policy layers, or automation until a concrete,
repeated need justifies the machinery. Unfinished parallel structures (such as the stalled `db/`
extraction and the empty `cli/`, `core/`, `containers/` placeholders) MUST either be driven to
completion and kept in sync with the code they duplicate, or removed - they MUST NOT quietly diverge.

Rationale: Duplicate and half-built layers are the main maintenance hazard in this repository;
keeping one authoritative implementation per concern is what keeps it changeable.

### VI. Maintainability And Clarity

Code MUST be written so that a professional developer who did not write it can read, change, and
verify it without guessing. The following rules apply to all new and modified code:

- Separation of concerns: UI code MUST NOT contain SQL or sync logic; persistence and sync MUST NOT
  depend on Qt widgets; each module and function MUST have one clear responsibility.
- DRY: a rule, query, or constant that exists in two places MUST be consolidated into one. When a
  second copy appears, the change that introduces it MUST remove the duplication.
- KISS: the simplest implementation that is correct MUST be chosen. Abstractions MUST NOT be added
  for a single use case.
- Clarity: names MUST describe intent (no abbreviations or single-letter names outside trivial loops),
  functions MUST be short enough to hold in one reading, and non-obvious decisions MUST be explained
  by a short comment or docstring stating the why. Comments MUST NOT restate what the code does.
- Explicit contracts: public functions MUST declare parameter and return types, and MUST document
  side effects and error behavior that a caller cannot infer from the signature.

Rationale: Maintenance cost dominates the lifetime cost of this application, and the project owner
requires the highest practical clarity. Separation, DRY, and KISS are what make a codebase
predictable to the next maintainer.

### VII. Documented Changes Delivered By Pull Request

Every change to this repository MUST be documented and delivered as a pull request to the project
owner's GitHub repository. No commit goes directly to `main`.

- Branches: each change, or each feature phase, is developed on its own branch and opened as a pull
  request against `main`.
- Documentation: a change is documented where it belongs. Code behavior is explained in the commit
  message and the pull request description. Feature decisions live in the feature's spec directory
  (`spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `tasks.md`), and MUST be updated
  in the same change when the decision changes. User-facing behavior is documented in the README or the
  docs site.
- Pull request description: MUST state what changed and why, link the task IDs the change completes, report
  the static gate results and the quickstart scenarios run with their outcomes, and list any open item.
- Review: agents MUST NOT merge pull requests. Agents MAY open, update, and comment on them. The project
  owner reviews and merges.
- Text: commit messages and pull request text follow the writing style rule (plain dashes) and MUST NOT name
  an agent as a commit co-author.
- Authorization: this principle is the project owner's standing authorization for an agent to create branches,
  push them to the owner's repository, and open pull requests. It does not authorize pushes to `main`,
  force-pushes, or merges.

Rationale: The owner must be able to trace every change to its reasons and evidence, and to review each one
before it reaches `main`. A pull request is the unit of that review.

## Technology And Data Constraints

- Tooling: the project is managed with `uv` and `just`; dependencies and runs go through `uv`, and
  common workflows (QA, tests, coverage, docs, resource generation) go through `just` recipes.
- Platform reality: some `just` recipes rely on Unix tools (`rm`, `find`, `lsof`) and need Git Bash
  on PATH when run on Windows; changes to recipes MUST keep this cross-platform expectation in mind.
- UI loading: `contact_book.ui` is loaded at runtime by `objectName`; renaming a widget MUST update
  the Python `require_widget`/`require_layout` lookups and the matching `GLOBAL_APP_STYLE` selectors
  together, in the same change.
- Secrets and local artifacts: Google OAuth client files and tokens live under
  `%APPDATA%\ContactManager` and MUST NOT be committed. Avoid committing incidental changes to the
  checked-in `contact_book.db` files.
- Writing style: use a plain dash `-`, never the em dash, in code, docs, and messages. Never
  auto-add an agent name as a commit co-author. Never hand-edit `CHANGELOG.md` or other
  auto-generated files.

## Development Workflow And Quality Gates

- Local gate: run the static checks (format, lint, import sort, type check) before proposing a change
  as complete. Do not write tests in the meantime (see Principle I).
- CI gate: a change MUST satisfy the exact lint commands CI runs before merge.
- UI standard: when running or screenshotting the app, hold a high bar for visual correctness; if
  something clearly looks wrong, fix it along the way even when it is outside the immediate task.
- Agent swarms: before invoking any feature that immediately spawns a large swarm of subagents
  (dynamic workflows, ultra code, and similar), explain the tradeoffs and get explicit user approval.
- Project agent rules: `contact_manager/AGENTS.md` and `CLAUDE.md` carry the authoritative,
  continuously maintained guidance; this constitution governs, and those files hold the operational
  detail.

## Governance

This constitution supersedes conflicting conventions and ad-hoc practice. When a rule here conflicts
with habit or expedience, the constitution wins.

- Amendments: changes to this document MUST be made deliberately, state what changed and why, and
  carry a version bump per the policy below. Deferred decisions MUST be recorded as explicit TODOs.
- Versioning policy (semantic): MAJOR for backward-incompatible governance or principle removals or
  redefinitions; MINOR for a new principle or materially expanded section; PATCH for clarifications,
  wording, and non-semantic refinements.
- Compliance: every change and review MUST verify compliance with these principles. Added complexity
  MUST be justified against Principle V, and the reviewer MUST reject unjustified complexity.
- Runtime guidance: use `CLAUDE.md` and `contact_manager/AGENTS.md` for day-to-day development
  guidance; keep them concise and current rather than duplicating code the repository already shows.

**Version**: 2.2.0 | **Ratified**: 2026-12-02 | **Last Amended**: 2026-12-02

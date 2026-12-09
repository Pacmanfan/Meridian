# WORK-000004: PostgreSQL database (D-01 approved) and the disk budget

**Status:** completed
**Type:** FEATURE
**Request:** requests/processing/2026-12-09-i-aprrove-a-1-a-2-examine-my-d-req-chat-20261209-002.md
**Requirements:** MER-DATA-012, MER-ACQ-014, MER-SEC-002
**Decision:** ADR-000205
**Evidence:** VER-000004
**Test-Suites:** meridian, meridian-db
**Test-Run:** 20261209T121948-2540175

## Scope

The user approved decision A-1 (D-01, one PostgreSQL database; start it) and asked under A-2 to
examine the disk and set a reasonable size goal. Start the database with the Phase 0 schema,
roles and migrations, and hold Meridian's disk use to a budget. Stage 2 sources are
REQ-CHAT-20261209-003.

## Implementation

- `deploy/compose.yaml`, `deploy/README.md`: PostgreSQL 18 (official image, already present) in
  container `meridian-postgres`, volume `meridian-pgdata`, published on 127.0.0.1:55432 only.
- `src/meridian/platform/database.py`: settings, keyring passwords (generated), SCRAM-SHA-256
  verifiers computed client-side, bootstrap of the owner/application roles and the database
  (idempotent), Alembic migrate/downgrade (engine disposed after use), status, whole-server size.
- `src/meridian/platform/dbserver.py`: start/stop/inspect through Docker Compose; no delete.
- `src/meridian/migrations/`: Alembic environment; 0001 = Phase 0 DDL unchanged (BEGIN/COMMIT
  removed); 0002 = application-role privileges (append-only tables SELECT/INSERT, retire-only
  tables UPDATE of `retired_at`, other tables UPDATE, no DELETE/TRUNCATE/DDL, default privileges).
- `src/meridian/platform/storage.py`: 50 GiB budget, 75 GiB free-space floor, report and check.
- `src/meridian/data/service.py`: storage report (data directory + database, last size remembered
  when the database is down), check before account snapshots, `database_up/status/migrate/stop`.
- `src/meridian/interfaces/cli/main.py`: `meridian db up|status|migrate|stop`; `meridian storage`.
- `pyproject.toml`: psycopg[binary], SQLAlchemy, Alembic; package data for the migrations;
  `.gitignore`: editable-install metadata.
- Disk examined: 1.8 TiB filesystem, 152 GiB free (92% used); largest folders Dropbox 318 GiB,
  Downloads 243 GiB; Docker 39 GiB of images (25 GiB reclaimable) and 10 GiB build cache.

## Tests

- New `tests/test_storage_budget.py` (budget states and limits, refusal before any request,
  remembered database size, server control with a simulated docker, generated passwords, SCRAM
  verifier format), `tests/test_cli.py` (`db status` without a server): 114 unit tests pass.
- New suite `meridian-db` (`tests/dbtest_database.py` with `tests/pgserver.py`, a throwaway
  container per run): bootstrap idempotent, roles without superuser rights, passwords stored only
  as SCRAM verifiers and absent from the server log, wrong password reported without it,
  migrations to head and back, 41 tables, application-role privilege matrix (14 statements),
  the Phase 0 smoke test (10 checks) on the migrated schema, whole-server size: 8 tests pass,
  no connection left open.
- t2 run 20261209T121948-2540175: PASS (an earlier run 20261209T121559-2501722 on the code before
  the engine-disposal fix also passed, including the development-system self-tests).
- Live: `meridian db up` created roles, database and schema 0002 on PostgreSQL 18.7; port bound
  to 127.0.0.1 only; no password in the server log; application role refused UPDATE/DELETE/
  TRUNCATE/DDL on facts and allowed retire/job updates; `meridian storage` reported 0.1 GiB of
  50 GiB, 151.7 GiB free against the 75 GiB floor (evidence attachment).

## Regression impact and documentation

- Account snapshots now refuse to start past the budget or floor; nothing else changes for
  E*TRADE. The unit suite stays on the system interpreter: the database libraries load only when
  a connection is made.
- Documentation: ADR-000205; MER-DATA-012 (platform.md), MER-ACQ-014 (data-acquisition.md) and
  manifest rows; decision register D-01 approved and D-12 interim; architecture 00, 01, 02, 12;
  `initial-schema.sql` header marks the adoption; `deploy/README.md`.

## Traceability

REQ-CHAT-20261209-002 -> MER-DATA-012, MER-ACQ-014, MER-SEC-002 -> WORK-000004 -> evidence (pending)

## Transitions

- 2026-12-09T17:15:56.607852+00:00 created in active by agent-dev-20261208223941-320244
- 2026-12-09T17:20:46.022279+00:00 active -> completed by agent-dev-20261208223941-320244

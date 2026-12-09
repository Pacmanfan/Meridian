# ADR-000205: PostgreSQL database and the disk budget

**Status:** ACCEPTED (the user approved decision A-1 on 2026-12-09: "I aprrove A-1", that is
D-01 and starting the database; for A-2 the user asked to "examine my disk space and make a
reasonable goal size", so the figures below are the agent's proposal under that instruction,
open to change)
**Date:** 2026-12-09
**Work:** REQ-CHAT-20261209-002
**Requirements:** `docs/requirements/platform.md` MER-DATA-012 (new), MER-SEC-002 (applied);
`docs/requirements/data-acquisition.md` MER-ACQ-014 (new)
**Amends:** Phase 0 decision register `docs/architecture/11-risks-and-decisions.md` D-01
(approved), D-10 (applied to the database); data-acquisition decisions A-1 and A-2
(`docs/architecture/12-data-acquisition.md`)

## Context

D-01 proposed one Python application over a single PostgreSQL database, run from a container
bound to the loopback address, with SQLAlchemy, psycopg 3 and Alembic. The Phase 0 schema
(`docs/architecture/schema/initial-schema.sql`, 41 tables) was validated on PostgreSQL 18.7 in a
throwaway container but never applied to a database that keeps data. Bulk public sources (SEC
company facts and submissions, FRED vintages) need the database (decision A-1).

The workstation, measured on 2026-12-09: one 1.8 TiB ext4 filesystem holds the system, the home
directory and Docker; 152 GiB free (92% used). The largest folders are `~/Dropbox` (318 GiB) and
`~/Downloads` (243 GiB); Docker holds 39 GiB of images, 25 GiB of them reclaimable, and a 10 GiB
build cache. PostgreSQL is not installed natively and installing it would need the user's
password; Docker is usable without it, and the user's other local services already run as
containers published on 127.0.0.1 only. The `postgres:18` image (18.7) was already present.

## Decision

1. **The server** is the official `postgres:18` image run by Docker Compose
   (`deploy/compose.yaml`, project `meridian`, container `meridian-postgres`, named volume
   `meridian-pgdata`), published on `127.0.0.1:55432` only (D-10, MER-SEC-002) and restarted with
   the machine (`unless-stopped`). The port is not PostgreSQL's default so it cannot collide with a
   native installation. The application itself still runs natively.
2. **Three roles** (`docs/architecture/02-data-architecture.md` section 2.10): the server
   superuser `postgres`, used only to create the other two and the database; `meridian_owner`,
   which owns database `meridian` and every object in it and runs the migrations (it is granted
   `pg_monitor` to measure the server's disk use); `meridian_app`, which Meridian's services use.
   Neither of the latter two can create roles or databases or bypass row security.
3. **Passwords** are 32-byte random values generated on first use and kept in the desktop keyring
   (`postgres/local/superuser_password`, `owner_password`, `app_password`), apart from the
   broker's and data providers' credentials (MER-SEC-003). Roles are given their passwords as
   SCRAM-SHA-256 verifiers computed in Meridian, so the plain password never reaches the server
   or its log. The superuser password reaches the container once, in the environment of
   `docker compose up`, which the image reads only when it initialises an empty volume.
4. **Schema changes are Alembic migrations** inside the package (`src/meridian/migrations/`,
   not a top-level `migrations/` as sketched in section 1.8, so they ship with the package and
   are covered by the test inputs), applied as the owner role, one transaction each, never by
   hand-run SQL. Migration 0001 is the Phase 0 DDL adopted unchanged (only its BEGIN/COMMIT
   removed); 0002 grants the application role: SELECT and INSERT on the append-only fact tables,
   SELECT, INSERT and UPDATE of `retired_at` only on the bitemporal reference intervals, SELECT,
   INSERT and UPDATE on the other tables, no DELETE or TRUNCATE anywhere and no schema changes;
   tables of later migrations default to SELECT and INSERT. A released migration is never edited.
5. **Libraries:** psycopg 3 (installed in the project environment, 3.3.10), SQLAlchemy 2 and
   Alembic (the 2.0.45 and 1.17.2 already installed on the workstation satisfy the declared
   minimums; D-01's table named 2.1 and 1.20, which are compatible and may be adopted later).
   They are imported only when a database connection is made, so the rest of Meridian, and its
   unit tests on the system interpreter, run without them.
6. **Operation** is through the command line: `meridian db up` (start; on first use create the
   passwords, roles, database and schema; apply pending migrations; idempotent), `meridian db
   status`, `meridian db migrate`, `meridian db stop`. There is deliberately no command that
   deletes the volume.
7. **Disk budget (A-2).** Meridian may occupy **50 GiB** in total — its data directory plus the
   whole PostgreSQL server (all databases and the write-ahead log) — and acquisition also stops
   while the filesystem's free space is at or below a **75 GiB floor**, whatever else is filling
   the disk. At 80% of the budget the report turns to `warning`. Acquisitions check before they
   start (`StorageReport.require_room`); `meridian storage` reports both limits. Overrides:
   `MERIDIAN_STORAGE_BUDGET_GIB`, `MERIDIAN_STORAGE_FLOOR_GIB`.

   Why these figures: section 2.9 estimates about 20 GiB of database and 10–15 GiB of files for
   the first year of the planned data, so 50 GiB covers it with room for the Stage 2 public
   sources (whose bulk SEC archives are kept as the latest copy, not one per day). Backups are
   excluded on purpose: a backup on the same disk does not survive the disk (D-12), and three
   generations would not fit beside the budget and the floor. With the budget full the disk keeps
   at least about 100 GiB free; the floor holds 75 GiB back for the user's other work (Docker
   builds, IQ data) in any case. Freeing the reclaimable Docker images or `~/Downloads` is the
   user's decision and was not touched.

## Consequences

* The database is running and holds the empty schema at revision 0002; credentials for it never
  appear in a file, a command line or the server log.
* D-11's interim keyring stays: the database exists now, but moving provider credentials into it
  under a master key is a separate change.
* Jobs, the raw-archive index and provider state are still files; they move to `ops` and `ingest`
  tables as the services that use them are built (Stage 2 onward).
* The integration tests (`tests/dbtest_database.py`, suite `meridian-db`) start their own
  throwaway server and never touch the user's database; they need Docker and the image.
* Backups (MER-SEC-005) are not implemented; they wait for a second device (D-12).

# Meridian's database server

PostgreSQL 18 in a Docker container, managed by `compose.yaml` in this folder and decided in
[ADR-000205](../docs/decisions/ADR-000205-postgresql-database-and-disk-budget.md). Meridian itself
runs natively from the project environment (`build/venv`).

## Everyday use

```bash
build/venv/bin/meridian db up       # start; the first run also creates passwords, roles, database, schema
build/venv/bin/meridian db status   # container state, server version, size, schema revision
build/venv/bin/meridian db migrate  # apply schema migrations added since the last run
build/venv/bin/meridian db stop     # stop the server; the data stays
build/venv/bin/meridian storage     # disk use against the 50 GiB budget and the 75 GiB free-space floor
```

The container restarts with the machine. `db up` is safe to repeat.

## Facts

| | |
|---|---|
| Container | `meridian-postgres`, image `postgres:18` |
| Address | `127.0.0.1:55432`, the loopback address only; database `meridian` |
| Data | Docker volume `meridian-pgdata` |
| Roles | `postgres` (set-up only), `meridian_owner` (owns the schema, runs migrations), `meridian_app` (Meridian's services: read and append, no deletes, no schema changes) |
| Passwords | Generated on first use, kept in the desktop keyring under `postgres/local/…`; never in a file |
| Schema | Alembic migrations in `src/meridian/migrations/` |

## Before connecting by hand

Use the owner role and take its password from the keyring, for example with Seahorse
("Passwords and Keys", entry "Meridian postgres local owner password"):

```bash
docker exec -it meridian-postgres psql -h 127.0.0.1 -U meridian_owner -d meridian
```

Change the schema only through a new migration, never by hand.

## Not provided here

* **Backups** do not exist yet: they need a second storage device (D-12 in
  [the decision register](../docs/architecture/11-risks-and-decisions.md)). Until then the
  database is not protected against a disk failure.
* **Deleting the database** has no command on purpose. `docker compose -f deploy/compose.yaml down`
  removes the container but keeps the volume; adding `-v` deletes every table irrecoverably.

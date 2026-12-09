"""Alembic migrations of Meridian's PostgreSQL schema (D-01, ADR-000205).

Applied by ``meridian db migrate`` (or ``meridian db up``) as the owner role,
never by hand-run SQL. Each migration runs in one transaction. A migration that
has been applied anywhere is never edited; a change is a new migration.
"""

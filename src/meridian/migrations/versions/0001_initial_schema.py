"""Initial schema: access control and audit, jobs and events, ingestion, security
master, market data, information events and research records.

The DDL is in 0001_initial_schema.sql, adopted from the Phase 0 proposal.

Revision ID: 0001
Revises:
"""

from pathlib import Path

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

SCHEMAS = ("research", "evt", "mkt", "ref", "ingest", "ops", "sec", "util")


def _execute_script(sql: str) -> None:
    # Through the driver without parameters: the script holds several statements,
    # dollar-quoted function bodies and literal '%' characters.
    op.get_bind().connection.driver_connection.execute(sql)


def upgrade() -> None:
    _execute_script(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    _execute_script("".join(f"DROP SCHEMA {schema} CASCADE;\n" for schema in SCHEMAS)
                    + "DROP EXTENSION IF EXISTS btree_gist;\n")

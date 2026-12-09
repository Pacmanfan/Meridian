"""Privileges of the application role (docs/architecture/02-data-architecture.md 2.10).

* Append-only fact tables: SELECT and INSERT only. The immutability triggers stay
  the second line of defence.
* Bitemporal reference intervals: SELECT, INSERT, and UPDATE of ``retired_at``
  only (the trigger allows nothing else).
* Every other table (entities and operational state such as jobs): SELECT,
  INSERT and UPDATE.
* No DELETE or TRUNCATE anywhere, no schema changes. Tables created by later
  migrations get SELECT and INSERT by default and nothing more until a
  migration grants it.

Revision ID: 0002
Revises: 0001
"""

import re

from alembic import context, op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

SCHEMAS = ("sec", "ops", "ingest", "ref", "mkt", "evt", "research")

# The tables of the immutability triggers in 0001_initial_schema.sql.
APPEND_ONLY = (
    "sec.audit_log", "ops.event_outbox", "ingest.raw_object", "ingest.dataset_licence",
    "mkt.price_bar_daily", "evt.information_event", "evt.analyst_rating_change",
    "evt.price_target_change", "evt.estimate_revision", "evt.corporate_action",
    "evt.consensus_snapshot", "research.dataset_snapshot", "ref.rating_term_map")
RETIRE_ONLY = (
    "ref.security_name", "ref.security_identifier", "ref.listing", "ref.classification",
    "ref.research_firm_alias", "ref.analyst_alias", "ref.universe_membership")


def _role(name: str) -> str:
    value = context.config.attributes.get(name)
    if not value or not re.fullmatch(r"[a-z_][a-z0-9_]{0,62}", value):
        raise RuntimeError(f"migration needs a valid {name}, got {value!r}")
    return value


def _execute(sql: str) -> None:
    op.get_bind().connection.driver_connection.execute(sql)


def _array(names) -> str:
    return "ARRAY[" + ", ".join(f"'{n}'" for n in names) + "]"


def upgrade() -> None:
    app, owner = _role("app_role"), _role("owner_role")
    schemas = ", ".join(SCHEMAS)
    statements = [f"GRANT USAGE ON SCHEMA {schemas}, util TO {app};"]
    for schema in SCHEMAS:
        statements += [
            f"GRANT SELECT, INSERT ON ALL TABLES IN SCHEMA {schema} TO {app};",
            f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA {schema} TO {app};",
            f"ALTER DEFAULT PRIVILEGES FOR ROLE {owner} IN SCHEMA {schema} "
            f"GRANT SELECT, INSERT ON TABLES TO {app};",
            f"ALTER DEFAULT PRIVILEGES FOR ROLE {owner} IN SCHEMA {schema} "
            f"GRANT USAGE, SELECT ON SEQUENCES TO {app};",
        ]
    statements += [f"GRANT UPDATE (retired_at) ON {table} TO {app};" for table in RETIRE_ONLY]
    statements.append(f"""
DO $$
DECLARE t text;
BEGIN
  FOR t IN
    SELECT c.oid::regclass::text FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
     WHERE n.nspname = ANY ({_array(SCHEMAS)}) AND c.relkind IN ('r', 'p') AND NOT c.relispartition
  LOOP
    IF NOT t = ANY ({_array(APPEND_ONLY + RETIRE_ONLY)}) THEN
      EXECUTE format('GRANT UPDATE ON %s TO {app}', t);
    END IF;
  END LOOP;
END
$$;""")
    _execute("\n".join(statements))


def downgrade() -> None:
    app, owner = _role("app_role"), _role("owner_role")
    statements = []
    for schema in SCHEMAS:
        statements += [
            f"ALTER DEFAULT PRIVILEGES FOR ROLE {owner} IN SCHEMA {schema} "
            f"REVOKE SELECT, INSERT ON TABLES FROM {app};",
            f"ALTER DEFAULT PRIVILEGES FOR ROLE {owner} IN SCHEMA {schema} "
            f"REVOKE USAGE, SELECT ON SEQUENCES FROM {app};",
            f"REVOKE ALL ON ALL TABLES IN SCHEMA {schema} FROM {app};",
            f"REVOKE ALL ON ALL SEQUENCES IN SCHEMA {schema} FROM {app};",
        ]
    statements.append(f"REVOKE USAGE ON SCHEMA {', '.join(SCHEMAS)}, util FROM {app};")
    _execute("\n".join(statements))

"""SEC EDGAR company data: filer observations, filings, XBRL facts and concept
labels in the new ``edgar`` schema.

The DDL is in 0004_sec_edgar.sql. Privileges of the application role: SELECT and
INSERT on every table, UPDATE on ``edgar.concept`` (descriptive labels, not
facts), and the same defaults for later tables of the schema.

Revision ID: 0004
Revises: 0003
"""

import re
from pathlib import Path

from alembic import context, op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def _role(name: str) -> str:
    value = context.config.attributes.get(name)
    if not value or not re.fullmatch(r"[a-z_][a-z0-9_]{0,62}", value):
        raise RuntimeError(f"migration needs a valid {name}, got {value!r}")
    return value


def _execute(sql: str) -> None:
    op.get_bind().connection.driver_connection.execute(sql)


def upgrade() -> None:
    app, owner = _role("app_role"), _role("owner_role")
    _execute(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8"))
    _execute(f"""
GRANT USAGE ON SCHEMA edgar TO {app};
GRANT SELECT, INSERT ON ALL TABLES IN SCHEMA edgar TO {app};
GRANT UPDATE (label, description) ON edgar.concept TO {app};
ALTER DEFAULT PRIVILEGES FOR ROLE {owner} IN SCHEMA edgar GRANT SELECT, INSERT ON TABLES TO {app};
ALTER DEFAULT PRIVILEGES FOR ROLE {owner} IN SCHEMA edgar GRANT USAGE, SELECT ON SEQUENCES TO {app};
""")


def downgrade() -> None:
    app, owner = _role("app_role"), _role("owner_role")
    _execute(f"""
ALTER DEFAULT PRIVILEGES FOR ROLE {owner} IN SCHEMA edgar REVOKE SELECT, INSERT ON TABLES FROM {app};
ALTER DEFAULT PRIVILEGES FOR ROLE {owner} IN SCHEMA edgar REVOKE USAGE, SELECT ON SEQUENCES FROM {app};
DROP SCHEMA edgar CASCADE;
""")

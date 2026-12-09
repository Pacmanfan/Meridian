"""Tables of the Stage 2 public sources: economic series (macro), CFTC
Commitments of Traders (mkt.cot_report) and OpenFIGI answers (ref.figi_observation).

The DDL is in 0003_public_sources.sql. Privileges of the application role: the
new tables in ``mkt`` and ``ref`` get SELECT and INSERT from the default
privileges of 0002; the new ``macro`` schema is granted here the same way, plus
UPDATE on ``macro.series`` (descriptive metadata, not facts).

Revision ID: 0003
Revises: 0002
"""

import re
from pathlib import Path

from alembic import context, op

revision = "0003"
down_revision = "0002"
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
GRANT USAGE ON SCHEMA macro TO {app};
GRANT SELECT, INSERT ON ALL TABLES IN SCHEMA macro TO {app};
GRANT UPDATE ON macro.series TO {app};
ALTER DEFAULT PRIVILEGES FOR ROLE {owner} IN SCHEMA macro GRANT SELECT, INSERT ON TABLES TO {app};
ALTER DEFAULT PRIVILEGES FOR ROLE {owner} IN SCHEMA macro GRANT USAGE, SELECT ON SEQUENCES TO {app};
""")


def downgrade() -> None:
    app, owner = _role("app_role"), _role("owner_role")
    _execute(f"""
ALTER DEFAULT PRIVILEGES FOR ROLE {owner} IN SCHEMA macro REVOKE SELECT, INSERT ON TABLES FROM {app};
ALTER DEFAULT PRIVILEGES FOR ROLE {owner} IN SCHEMA macro REVOKE USAGE, SELECT ON SEQUENCES FROM {app};
DROP TABLE ref.figi_observation;
DROP TABLE mkt.cot_report;
DROP SCHEMA macro CASCADE;
""")

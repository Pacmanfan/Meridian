"""Alembic environment: migrations run only on the connection that
:meth:`meridian.platform.database.Database.migrate` supplies (owner role, one
transaction). There is no offline (SQL-script) mode."""

from alembic import context

connection = context.config.attributes.get("connection")
if connection is None:
    raise RuntimeError("run migrations through `meridian db migrate`, which supplies the connection")

context.configure(connection=connection, target_metadata=None, transactional_ddl=True)
with context.begin_transaction():
    context.run_migrations()

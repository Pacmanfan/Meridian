"""Meridian's PostgreSQL database: settings, roles and schema migrations (D-01, ADR-000205).

Three roles, as designed in docs/architecture/02-data-architecture.md section 2.10:

* ``postgres`` — the server's superuser; used only to create the two roles below
  and the database.
* the **owner** role (``meridian_owner``) owns the database and every object in
  it and runs the migrations.
* the **application** role (``meridian_app``) is what Meridian's services use:
  it reads and appends; it cannot change the schema, and on the append-only
  tables it cannot update, delete or truncate (migration 0002).

Passwords are generated on first use and kept in the desktop keyring
(``postgres/local/*``). They are sent to the server only as SCRAM-SHA-256
verifiers, so the plain password never reaches the server or its logs.

The database libraries (psycopg, SQLAlchemy, Alembic) are imported when a
connection is made, so the rest of Meridian runs without them.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets as _random
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from meridian.platform.secrets import SecretRef, SecretStore

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"

SUPERUSER = "postgres"
SUPERUSER_PASSWORD = SecretRef("postgres", "local", "superuser_password")
OWNER_PASSWORD = SecretRef("postgres", "local", "owner_password")
APP_PASSWORD = SecretRef("postgres", "local", "app_password")


class DatabaseUnavailable(RuntimeError):
    pass


class DatabaseError(RuntimeError):
    pass


@dataclass(frozen=True)
class DatabaseSettings:
    host: str = "127.0.0.1"
    port: int = 55432
    name: str = "meridian"
    owner_role: str = "meridian_owner"
    app_role: str = "meridian_app"
    connect_timeout: int = 5

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "DatabaseSettings":
        env = os.environ if env is None else env
        return cls(host=env.get("MERIDIAN_DB_HOST") or cls.host,
                   port=int(env.get("MERIDIAN_DB_PORT") or cls.port),
                   name=env.get("MERIDIAN_DB_NAME") or cls.name)

    def describe(self) -> str:
        return f"{self.host}:{self.port}/{self.name}"


def scram_verifier(password: str, iterations: int = 4096, salt: bytes | None = None) -> str:
    """The SCRAM-SHA-256 verifier PostgreSQL stores for ``password`` (RFC 7677,
    PostgreSQL's ``pg_authid.rolpassword`` format)."""
    salt = salt if salt is not None else os.urandom(16)
    salted = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    client_key = hmac.new(salted, b"Client Key", hashlib.sha256).digest()
    stored_key = hashlib.sha256(client_key).digest()
    server_key = hmac.new(salted, b"Server Key", hashlib.sha256).digest()

    def b64(data: bytes) -> str:
        return base64.b64encode(data).decode("ascii")

    return f"SCRAM-SHA-256${iterations}:{b64(salt)}${b64(stored_key)}:{b64(server_key)}"


class Database:
    def __init__(self, settings: DatabaseSettings, secrets: SecretStore) -> None:
        self.settings = settings
        self._secrets = secrets

    # -- credentials -----------------------------------------------------------------

    def password(self, ref: SecretRef, create: bool = False) -> str:
        value = self._secrets.get(ref)
        if not value:
            if not create:
                raise DatabaseError(f"no {ref.item.replace('_', ' ')} in the keyring; run `meridian db up`")
            value = _random.token_urlsafe(32)
            self._secrets.set(ref, value)
        return value

    def ensure_passwords(self) -> None:
        for ref in (SUPERUSER_PASSWORD, OWNER_PASSWORD, APP_PASSWORD):
            self.password(ref, create=True)

    def _login(self, role: str) -> tuple[str, str]:
        if role == "superuser":
            return SUPERUSER, self.password(SUPERUSER_PASSWORD)
        if role == "owner":
            return self.settings.owner_role, self.password(OWNER_PASSWORD)
        if role == "app":
            return self.settings.app_role, self.password(APP_PASSWORD)
        raise ValueError(f"unknown role {role!r}")

    # -- connections -------------------------------------------------------------------

    def connect(self, role: str = "app", dbname: str | None = None, autocommit: bool = False):
        user, password = self._login(role)
        try:
            import psycopg
        except ImportError:
            raise DatabaseUnavailable("the PostgreSQL driver (psycopg) is not installed; "
                                      "install Meridian with its dependencies") from None
        try:
            return psycopg.connect(host=self.settings.host, port=self.settings.port,
                                   dbname=dbname or self.settings.name, user=user, password=password,
                                   connect_timeout=self.settings.connect_timeout,
                                   application_name="meridian", autocommit=autocommit)
        except psycopg.OperationalError as exc:
            first = str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__
            raise DatabaseUnavailable(f"cannot connect to PostgreSQL at {self.settings.describe()} "
                                      f"as {user}: {first}") from None

    def engine(self, role: str = "app"):
        """A SQLAlchemy engine for the application's services."""
        from sqlalchemy import URL, create_engine

        user, password = self._login(role)
        url = URL.create("postgresql+psycopg", username=user, password=password,
                         host=self.settings.host, port=self.settings.port, database=self.settings.name)
        return create_engine(url, pool_pre_ping=True,
                             connect_args={"connect_timeout": self.settings.connect_timeout,
                                           "application_name": "meridian"})

    # -- set-up ------------------------------------------------------------------------

    def bootstrap(self) -> list[str]:
        """Create or update the owner and application roles and the database.
        Idempotent; returns what it did."""
        from psycopg import sql

        done = []
        s = self.settings
        with self.connect("superuser", dbname="postgres", autocommit=True) as conn:
            for role, ref in ((s.owner_role, OWNER_PASSWORD), (s.app_role, APP_PASSWORD)):
                verifier = scram_verifier(self.password(ref))
                exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone()
                verb = "ALTER" if exists else "CREATE"
                conn.execute(sql.SQL(
                    verb + " ROLE {} WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION "
                    "NOBYPASSRLS PASSWORD {}").format(sql.Identifier(role), sql.Literal(verifier)))
                done.append(f"{'updated' if exists else 'created'} role {role}")
            if not conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (s.name,)).fetchone():
                conn.execute(sql.SQL("CREATE DATABASE {} OWNER {} ENCODING 'UTF8' TEMPLATE template0").format(
                    sql.Identifier(s.name), sql.Identifier(s.owner_role)))
                done.append(f"created database {s.name}")
            # disk-use measurement for the storage budget (sizes of all databases, WAL)
            conn.execute(sql.SQL("GRANT pg_monitor TO {}").format(sql.Identifier(s.owner_role)))
            conn.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(s.name)))
            conn.execute(sql.SQL("GRANT CONNECT, TEMPORARY ON DATABASE {} TO {}").format(
                sql.Identifier(s.name), sql.Identifier(s.app_role)))
        return done

    # -- migrations ----------------------------------------------------------------------

    def _alembic_config(self, connection=None):
        from alembic.config import Config

        config = Config()
        config.set_main_option("script_location", str(MIGRATIONS_DIR))
        config.attributes["connection"] = connection
        config.attributes["app_role"] = self.settings.app_role
        config.attributes["owner_role"] = self.settings.owner_role
        return config

    def head_revision(self) -> str | None:
        from alembic.script import ScriptDirectory

        return ScriptDirectory.from_config(self._alembic_config()).get_current_head()

    def current_revision(self) -> str | None:
        with self.connect("owner") as conn:
            if conn.execute("SELECT to_regclass('public.alembic_version')").fetchone()[0] is None:
                return None
            row = conn.execute("SELECT version_num FROM public.alembic_version").fetchone()
            return row[0] if row else None

    def migrate(self, target: str = "head") -> dict:
        """Apply migrations up to ``target`` as the owner role, in one transaction."""
        from alembic import command

        before = self.current_revision()
        engine = self.engine("owner")
        try:
            with engine.begin() as connection:
                command.upgrade(self._alembic_config(connection), target)
        finally:
            engine.dispose()  # close the pooled connection now, not at garbage collection
        return {"from": before, "to": self.current_revision()}

    def downgrade(self, target: str) -> dict:
        """Revert migrations down to ``target`` (tests and recovery only)."""
        from alembic import command

        before = self.current_revision()
        engine = self.engine("owner")
        try:
            with engine.begin() as connection:
                command.downgrade(self._alembic_config(connection), target)
        finally:
            engine.dispose()
        return {"from": before, "to": self.current_revision()}

    # -- status ----------------------------------------------------------------------------

    def size_bytes(self) -> int:
        """The whole server's disk use: every database plus the write-ahead log
        (the owner role reads these through ``pg_monitor``)."""
        with self.connect("owner") as conn:
            return int(conn.execute(
                "SELECT (SELECT sum(pg_database_size(datname)) FROM pg_database)"
                " + (SELECT coalesce(sum(size), 0) FROM pg_ls_waldir())").fetchone()[0])

    def status(self) -> dict:
        result = {"address": self.settings.describe(), "reachable": False}
        try:
            with self.connect("owner") as conn:
                result["reachable"] = True
                result["server_version"] = conn.execute("SHOW server_version").fetchone()[0]
                result["database_bytes"] = int(conn.execute(
                    "SELECT pg_database_size(current_database())").fetchone()[0])
        except (DatabaseUnavailable, DatabaseError) as exc:
            result["error"] = str(exc)
            return result
        result["revision"] = self.current_revision()
        result["head"] = self.head_revision()
        result["up_to_date"] = result["revision"] == result["head"]
        return result

"""Database set-up, migrations and privileges against a real PostgreSQL 18 server
(ADR-000205). Run by the ``meridian-db`` suite with the project environment:

    build/venv/bin/python -m unittest discover -s tests -t . -p 'dbtest_*.py'

A throwaway container is started for the module (tests/pgserver.py); Docker and
the ``postgres:18`` image are required.
"""

import unittest
from pathlib import Path

from meridian.platform.database import (
    APP_PASSWORD, OWNER_PASSWORD, SUPERUSER_PASSWORD, Database, DatabaseSettings, DatabaseUnavailable)
from meridian.platform.secrets import MemorySecretStore
from tests.pgserver import ThrowawayServer

ROOT = Path(__file__).resolve().parent.parent
SMOKE_TEST = ROOT / "docs" / "architecture" / "schema" / "schema-smoke-test.sql"
SERVER: ThrowawayServer | None = None
TABLES_IN_0001 = 41
TABLES_IN_0003 = 4  # macro.series, macro.observation, mkt.cot_report, ref.figi_observation
TABLES_IN_0004 = 4  # edgar.company_observation, edgar.filing, edgar.fact, edgar.concept
HEAD = "0004"


def setUpModule():
    global SERVER
    SERVER = ThrowawayServer().start()


def tearDownModule():
    if SERVER is not None:
        SERVER.stop()


def new_database(name: str) -> tuple[Database, MemorySecretStore]:
    store = MemorySecretStore({SUPERUSER_PASSWORD: SERVER.password})
    db = Database(DatabaseSettings(port=SERVER.port, name=name), store)
    db.ensure_passwords()
    return db, store


class DatabaseSetupTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db, cls.store = new_database("meridian_setup")
        cls.first = cls.db.bootstrap()
        cls.migrated = cls.db.migrate()

    def test_bootstrap_creates_roles_and_database_then_is_idempotent(self):
        # Roles belong to the server, so the first test class to run creates them.
        self.assertRegex(self.first[0], r"^(created|updated) role meridian_owner$")
        self.assertRegex(self.first[1], r"^(created|updated) role meridian_app$")
        self.assertEqual(self.first[2:], ["created database meridian_setup"])
        self.assertEqual(self.db.bootstrap(), ["updated role meridian_owner", "updated role meridian_app"])
        with self.db.connect("superuser", dbname="postgres") as conn:
            roles = conn.execute(
                "SELECT rolname, rolsuper, rolcreatedb, rolcreaterole, rolbypassrls FROM pg_roles "
                "WHERE rolname LIKE 'meridian_%' ORDER BY 1").fetchall()
            owner = conn.execute("SELECT pg_get_userbyid(datdba) FROM pg_database "
                                 "WHERE datname = 'meridian_setup'").fetchone()[0]
        self.assertEqual(roles, [("meridian_app", False, False, False, False),
                                 ("meridian_owner", False, False, False, False)])
        self.assertEqual(owner, "meridian_owner")

    def test_passwords_reach_the_server_only_as_scram_verifiers(self):
        with self.db.connect("superuser", dbname="postgres") as conn:
            stored = conn.execute("SELECT rolpassword FROM pg_authid WHERE rolname LIKE 'meridian_%'").fetchall()
        self.assertTrue(all(row[0].startswith("SCRAM-SHA-256$4096:") for row in stored))
        logs = SERVER.logs()
        for ref in (OWNER_PASSWORD, APP_PASSWORD):
            self.assertNotIn(self.store.get(ref), logs)
        # and the verifiers work: both roles log in with the keyring passwords
        for role in ("owner", "app"):
            with self.db.connect(role) as conn:
                self.assertEqual(conn.execute("SELECT 1").fetchone()[0], 1)

    def test_wrong_password_is_reported_without_the_password(self):
        store = MemorySecretStore({OWNER_PASSWORD: "wrong-password-value"})
        db = Database(DatabaseSettings(port=SERVER.port, name="meridian_setup"), store)
        with self.assertRaises(DatabaseUnavailable) as caught:
            db.connect("owner")
        self.assertIn("password authentication failed", str(caught.exception))
        self.assertNotIn("wrong-password-value", str(caught.exception))

    def test_migrations_reach_head(self):
        self.assertEqual(self.migrated, {"from": None, "to": HEAD})
        status = self.db.status()
        self.assertTrue(status["reachable"])
        self.assertTrue(status["server_version"].startswith("18."))
        self.assertEqual((status["revision"], status["head"], status["up_to_date"]), (HEAD, HEAD, True))
        with self.db.connect("owner") as conn:
            tables = conn.execute(
                "SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                "WHERE n.nspname IN ('sec','ops','ingest','ref','mkt','evt','research','macro','edgar') "
                "AND c.relkind IN ('r','p') AND NOT c.relispartition").fetchone()[0]
        self.assertEqual(tables, TABLES_IN_0001 + TABLES_IN_0003 + TABLES_IN_0004)
        self.assertEqual(self.db.migrate(), {"from": HEAD, "to": HEAD})

    def test_size_counts_the_whole_server(self):
        with self.db.connect("owner") as conn:
            own = conn.execute("SELECT pg_database_size(current_database())").fetchone()[0]
        self.assertGreater(self.db.size_bytes(), own)


class ApplicationRoleTest(unittest.TestCase):
    """docs/architecture/02-data-architecture.md section 2.10: the application
    reads and appends; it cannot rewrite history or change the schema."""

    @classmethod
    def setUpClass(cls):
        cls.db, _ = new_database("meridian_privileges")
        cls.db.bootstrap()
        cls.db.migrate()

    def attempt(self, statement: str) -> str:
        import psycopg

        with self.db.connect("app") as conn:
            try:
                conn.execute(statement)
                conn.rollback()
                return "allowed"
            except psycopg.errors.InsufficientPrivilege:
                return "refused"

    def test_privileges(self):
        expected = {
            "SELECT count(*) FROM evt.information_event": "allowed",
            "INSERT INTO ingest.provider (code, name, kind) VALUES ('t', 'T', 'reference')": "allowed",
            "UPDATE evt.information_event SET observed_at = now()": "refused",
            "DELETE FROM evt.information_event": "refused",
            "TRUNCATE mkt.price_bar_daily": "refused",
            "UPDATE mkt.price_bar_daily SET close = 1": "refused",
            "DELETE FROM ops.job": "refused",
            "UPDATE ops.job SET status = status WHERE false": "allowed",
            "UPDATE ref.listing SET retired_at = now() WHERE false": "allowed",
            "UPDATE ref.listing SET ticker = 'X' WHERE false": "refused",
            "CREATE TABLE evt.extra (i int)": "refused",
            "DROP TABLE ops.job": "refused",
            "ALTER TABLE ops.job ADD COLUMN x int": "refused",
            "DELETE FROM sec.audit_log": "refused",
            "SELECT count(*) FROM macro.observation": "allowed",
            "UPDATE macro.observation SET value = 1": "refused",
            "DELETE FROM mkt.cot_report": "refused",
            "TRUNCATE ref.figi_observation": "refused",
            "UPDATE macro.series SET title = title WHERE false": "allowed",
            "DELETE FROM macro.series": "refused",
            "CREATE TABLE macro.extra (i int)": "refused",
            "SELECT count(*) FROM edgar.fact": "allowed",
            "UPDATE edgar.fact SET value = 0": "refused",
            "DELETE FROM edgar.filing": "refused",
            "TRUNCATE edgar.company_observation": "refused",
            "UPDATE edgar.concept SET label = label WHERE false": "allowed",
            "UPDATE edgar.concept SET tag = tag WHERE false": "refused",
            "DELETE FROM edgar.concept": "refused",
        }
        actual = {statement: self.attempt(statement) for statement in expected}
        self.assertEqual(actual, expected)


class SchemaBehaviourTest(unittest.TestCase):
    """The Phase 0 smoke test (ten properties of the schema) passes on the
    migrated database, as it did on the proposal's DDL."""

    def test_phase0_smoke_test_passes_on_the_migrated_schema(self):
        db, store = new_database("meridian_smoke")
        db.bootstrap()
        db.migrate()
        result = SERVER.psql("meridian_owner", store.get(OWNER_PASSWORD), "meridian_smoke",
                             SMOKE_TEST.read_text())
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])
        self.assertIn("all 10 checks passed", result.stdout)


class DowngradeTest(unittest.TestCase):
    def test_round_trip(self):
        db, _ = new_database("meridian_roundtrip")
        db.bootstrap()
        db.migrate()
        self.assertEqual(db.downgrade("0003"), {"from": HEAD, "to": "0003"})
        with db.connect("owner") as conn:
            self.assertIsNone(conn.execute("SELECT to_regnamespace('edgar')").fetchone()[0])
            self.assertIsNotNone(conn.execute("SELECT to_regclass('mkt.cot_report')").fetchone()[0])
        self.assertEqual(db.downgrade("0002"), {"from": "0003", "to": "0002"})
        with db.connect("owner") as conn:
            self.assertIsNone(conn.execute("SELECT to_regclass('mkt.cot_report')").fetchone()[0])
            self.assertIsNone(conn.execute("SELECT to_regnamespace('macro')").fetchone()[0])
        self.assertEqual(db.downgrade("base"), {"from": "0002", "to": None})
        with db.connect("owner") as conn:
            left = conn.execute("SELECT count(*) FROM pg_namespace WHERE nspname IN "
                                "('util','sec','ops','ingest','ref','mkt','evt','research','macro','edgar')"
                                ).fetchone()[0]
        self.assertEqual(left, 0)
        self.assertEqual(db.migrate(), {"from": None, "to": HEAD})


if __name__ == "__main__":
    unittest.main()

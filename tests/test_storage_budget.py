"""Disk budget, database-server control and database credentials (ADR-000205),
without a database: the server and the database are simulated."""

import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from meridian.platform.database import (
    APP_PASSWORD, OWNER_PASSWORD, SUPERUSER_PASSWORD, Database, DatabaseError, DatabaseSettings,
    DatabaseUnavailable, scram_verifier)
from meridian.platform.dbserver import DatabaseServer, DatabaseServerError
from meridian.platform.secrets import MemorySecretStore
from meridian.platform.storage import GIB, StorageBudget, StorageExhausted, StorageReport, directory_bytes
from tests.fakes import Harness


class BudgetTest(unittest.TestCase):
    def report(self, used, free, budget=50, floor=75):
        return StorageReport({"archive": int(used * GIB)}, int(free * GIB),
                             StorageBudget(budget * GIB, floor * GIB))

    def test_defaults_and_overrides(self):
        default = StorageBudget.from_env({})
        self.assertEqual((default.budget_bytes, default.floor_bytes), (50 * GIB, 75 * GIB))
        custom = StorageBudget.from_env({"MERIDIAN_STORAGE_BUDGET_GIB": "20",
                                         "MERIDIAN_STORAGE_FLOOR_GIB": "10.5"})
        self.assertEqual((custom.budget_bytes, custom.floor_bytes), (20 * GIB, int(10.5 * GIB)))
        with self.assertRaises(ValueError):
            StorageBudget.from_env({"MERIDIAN_STORAGE_BUDGET_GIB": "0"})

    def test_states(self):
        self.assertEqual(self.report(1, 150).state, "ok")
        self.assertEqual(self.report(41, 150).state, "warning")
        self.assertEqual(self.report(50, 150).state, "exceeded")
        self.assertEqual(self.report(1, 75).state, "low_disk")

    def test_room_is_checked_against_both_limits_including_the_incoming_bytes(self):
        report = self.report(40, 100)
        report.require_room(5 * GIB)
        with self.assertRaisesRegex(StorageExhausted, "budget of 50.0 GiB"):
            report.require_room(10 * GIB)
        with self.assertRaisesRegex(StorageExhausted, "floor of 75.0 GiB"):
            self.report(1, 80).require_room(5 * GIB)

    def test_report_is_readable(self):
        data = self.report(10, 150).to_dict()
        self.assertEqual((data["used"], data["budget"], data["state"]), ("10.0 GiB", "50.0 GiB", "ok"))
        self.assertEqual(data["used_percent_of_budget"], 20.0)

    def test_directory_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a").mkdir()
            (root / "a" / "x").write_bytes(b"12345")
            (root / "y").write_bytes(b"123")
            self.assertEqual(directory_bytes(root), 8)
            self.assertEqual(directory_bytes(root / "missing"), 0)


class FakeDatabase:
    def __init__(self, size=None):
        self.size = size

    def size_bytes(self):
        if self.size is None:
            raise DatabaseUnavailable("not running")
        return self.size


class ServiceBudgetTest(unittest.TestCase):
    def setUp(self):
        self.h = Harness()
        self.service = self.h.service

    def tearDown(self):
        self.h.cleanup()

    def test_acquisition_refused_when_over_budget_and_nothing_is_sent(self):
        self.service.budget = StorageBudget(budget_bytes=1, floor_bytes=0)
        self.service.database = FakeDatabase(size=10)
        with self.assertRaisesRegex(StorageExhausted, "exceed its budget"):
            self.service.run_account_snapshot("etrade", "sandbox")
        self.assertEqual(self.h.transport.paths(), [])

    def test_acquisition_refused_when_free_space_is_at_the_floor(self):
        self.service.budget = StorageBudget(budget_bytes=10 ** 15, floor_bytes=10 ** 18)
        with self.assertRaisesRegex(StorageExhausted, "below the floor"):
            self.service.run_account_snapshot("etrade", "sandbox")
        self.assertEqual(self.h.transport.paths(), [])

    def test_database_size_is_remembered_for_when_it_is_not_reachable(self):
        report = self.service.storage_report()
        self.assertEqual(report.parts["database"], 0)
        self.assertIn("never measured", report.notes[0])
        self.service.database = FakeDatabase(size=1234)
        self.assertEqual(self.service.storage_report().parts["database"], 1234)
        self.service.database = FakeDatabase(size=None)
        report = self.service.storage_report()
        self.assertEqual(report.parts["database"], 1234)
        self.assertIn("last measured", report.notes[0])

    def test_storage_usage_shape(self):
        usage = self.service.storage_usage()
        self.assertEqual(set(usage["parts"]), {"broker", "archive", "state", "jobs", "database"})
        self.assertIn(usage["state"], ("ok", "warning", "exceeded", "low_disk"))


class Completed:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode, self.stdout, self.stderr = returncode, stdout, stderr


class ServerControlTest(unittest.TestCase):
    INSPECT = json.dumps([{"State": {"Status": "running", "Health": {"Status": "healthy"},
                                     "StartedAt": "2026-12-09T17:10:59Z"},
                           "Config": {"Image": "postgres:18"},
                           "NetworkSettings": {"Ports": {"5432/tcp": [{"HostIp": "127.0.0.1",
                                                                       "HostPort": "55432"}]}}}])

    def setUp(self):
        self.calls = []
        self.compose = Path(tempfile.mkdtemp()) / "compose.yaml"
        self.compose.write_text("services: {}\n")

    def runner(self, *responses):
        responses = list(responses)

        def run(argv, **kwargs):
            self.calls.append((argv, kwargs.get("env", {})))
            return responses.pop(0)
        return run

    def test_up_passes_password_in_environment_only_and_waits(self):
        server = DatabaseServer(self.compose, self.runner(Completed(), Completed(stdout=self.INSPECT)))
        state = server.up("s3cret-pw", 55432)
        argv, env = self.calls[0]
        self.assertEqual(argv[:5], ["docker", "compose", "-f", str(self.compose), "up"])
        self.assertIn("--wait", argv)
        self.assertNotIn("s3cret-pw", " ".join(argv))
        self.assertEqual(env["MERIDIAN_PG_SUPERUSER_PASSWORD"], "s3cret-pw")
        self.assertEqual(env["MERIDIAN_DB_PORT"], "55432")
        self.assertEqual(state, {"container": "running", "health": "healthy", "image": "postgres:18",
                                 "published": ["127.0.0.1:55432"], "started_at": "2026-12-09T17:10:59Z"})

    def test_absent_container(self):
        server = DatabaseServer(self.compose, self.runner(
            Completed(1, stderr="Error: No such object: meridian-postgres")))
        self.assertEqual(server.state()["container"], "absent")

    def test_compose_failure_is_reported(self):
        server = DatabaseServer(self.compose, self.runner(Completed(1, stderr="line1\nport is already allocated")))
        with self.assertRaisesRegex(DatabaseServerError, "port is already allocated"):
            server.up("pw", 55432)

    def test_missing_compose_file(self):
        server = DatabaseServer(self.compose.parent / "nope.yaml", self.runner())
        with self.assertRaisesRegex(DatabaseServerError, "compose file not found"):
            server.stop()

    def test_timeout_is_reported(self):
        def run(argv, **kwargs):
            raise subprocess.TimeoutExpired(argv, 1)
        with self.assertRaisesRegex(DatabaseServerError, "did not finish"):
            DatabaseServer(self.compose, run).state()


class CredentialTest(unittest.TestCase):
    def test_passwords_are_created_once_in_the_secret_store(self):
        store = MemorySecretStore()
        db = Database(DatabaseSettings(), store)
        with self.assertRaisesRegex(DatabaseError, "meridian db up"):
            db.password(OWNER_PASSWORD)
        db.ensure_passwords()
        first = {ref: store.get(ref) for ref in (SUPERUSER_PASSWORD, OWNER_PASSWORD, APP_PASSWORD)}
        self.assertEqual(len(set(first.values())), 3)
        self.assertTrue(all(len(v) >= 40 for v in first.values()))
        db.ensure_passwords()
        self.assertEqual(first, {ref: store.get(ref) for ref in first})

    def test_scram_verifier_format(self):
        verifier = scram_verifier("password", salt=b"\x00" * 16)
        self.assertRegex(verifier, r"^SCRAM-SHA-256\$4096:[A-Za-z0-9+/=]+\$[A-Za-z0-9+/=]{44}:[A-Za-z0-9+/=]{44}$")
        self.assertNotIn("password", verifier)
        self.assertEqual(verifier, scram_verifier("password", salt=b"\x00" * 16))
        self.assertNotEqual(scram_verifier("password"), scram_verifier("password"))

    def test_settings_from_environment(self):
        settings = DatabaseSettings.from_env({"MERIDIAN_DB_PORT": "6000", "MERIDIAN_DB_NAME": "x"})
        self.assertEqual((settings.host, settings.port, settings.name), ("127.0.0.1", 6000, "x"))
        self.assertTrue(re.fullmatch(r"127\.0\.0\.1:6000/x", settings.describe()))


if __name__ == "__main__":
    unittest.main()

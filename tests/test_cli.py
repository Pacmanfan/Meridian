"""The ``meridian`` command over the application service, with simulated E*TRADE."""

import contextlib
import io
import json
import unittest

from meridian.interfaces.cli.main import EXIT_SIGN_IN, main
from tests.fakes import ACCOUNT_ID, SENSITIVE, Harness


class CliTest(unittest.TestCase):
    def setUp(self):
        self.h = Harness()

    def tearDown(self):
        self.h.cleanup()

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(argv), service=self.h.service)
        return code, out.getvalue(), err.getvalue()

    def assert_clean(self, text):
        for value in SENSITIVE:
            self.assertNotIn(value, text)

    def test_check(self):
        code, out, err = self.run_cli("etrade", "check")
        self.assertEqual(code, 0, err)
        self.assertIn("consumer_key_accepted: True", out)
        self.assert_clean(out + err)

    def test_snapshot_and_show(self):
        code, out, err = self.run_cli("--json", "etrade", "snapshot")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["status"], "succeeded")
        code, out, err = self.run_cli("etrade", "show")
        self.assertEqual(code, 0, err)
        self.assertIn("****0000", out)
        self.assertIn("total value: 12345.67", out)
        self.assertIn("AAPL: 10", out)
        self.assertNotIn(ACCOUNT_ID, out)
        self.assert_clean(out + err)

    def test_sign_in_needed_exit_status(self):
        self.h.tokens.clear_access()
        code, out, err = self.run_cli("etrade", "snapshot")
        self.assertEqual(code, EXIT_SIGN_IN)
        code, out, _ = self.run_cli("etrade", "session")
        self.assertIn("status: absent", out)

    def test_login_without_terminal_prints_next_step(self):
        self.h.tokens.clear_access()
        code, out, err = self.run_cli("etrade", "login", "--no-browser")
        self.assertEqual(code, 0, err)
        self.assertIn("meridian etrade verify --env sandbox", out)
        self.assert_clean(out)
        code, out, err = self.run_cli("etrade", "verify", "AB12C")
        self.assertEqual(code, 0, err)
        self.assertIn("status: active", out)
        self.assert_clean(out + err)

    def test_pause_and_resume(self):
        code, out, _ = self.run_cli("--json", "acquisition", "pause", "--reason", "maintenance")
        self.assertEqual(json.loads(out)["global"]["reason"], "maintenance")
        code, out, _ = self.run_cli("--json", "etrade", "snapshot")
        self.assertEqual(json.loads(out)["status"], "paused")
        self.run_cli("acquisition", "resume")
        code, out, _ = self.run_cli("--json", "etrade", "snapshot")
        self.assertEqual(json.loads(out)["status"], "succeeded")

    def test_status_licences_providers_jobs_storage(self):
        self.run_cli("etrade", "snapshot")
        for argv in (("status",), ("licences",), ("providers",), ("jobs",), ("storage",)):
            code, out, err = self.run_cli(*argv)
            self.assertEqual(code, 0, (argv, err))
            self.assert_clean(out)

    def test_database_status_without_a_server(self):
        class NoServer:
            def state(self):
                return {"container": "absent", "health": None, "image": None}
        self.h.service.db_server = NoServer()
        code, out, err = self.run_cli("--json", "db", "status")
        self.assertEqual(code, 1, err)
        result = json.loads(out)
        self.assertEqual(result["server"]["container"], "absent")
        self.assertFalse(result["database"]["reachable"])
        self.assertIn("meridian db up", result["database"]["error"])

    def test_errors_are_redacted(self):
        code, out, err = self.run_cli("etrade", "quote", "BAD SYMBOL!")
        self.assertEqual(code, 1)
        self.assertIn("not a valid symbol", err)
        self.assert_clean(err)


if __name__ == "__main__":
    unittest.main()

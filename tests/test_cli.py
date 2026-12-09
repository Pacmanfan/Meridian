"""The ``meridian`` command over the application service, with simulated E*TRADE."""

import contextlib
import io
import json
import unittest

from meridian.interfaces.cli.main import EXIT_SIGN_IN, main
from tests.fakes import ACCOUNT_ID, SENSITIVE, Harness, response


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




class PublicSourceCliTest(unittest.TestCase):
    """cftc, bls, openfigi, terms and data commands (ADR-000206)."""

    def setUp(self):
        import tempfile
        from pathlib import Path

        from meridian.data.service import AcquisitionService
        from meridian.platform.config import Settings
        from meridian.platform.secrets import MemorySecretStore
        from meridian.platform.storage import StorageBudget
        from tests.fakes import FakeClock, FakeTransport, FakeWarehouse
        from tests.test_public_sources import COT_PATH, bls_answer, cot_row

        self._tmp = tempfile.TemporaryDirectory()
        self.transport = FakeTransport()
        self.transport.add(COT_PATH, response(200, [cot_row("2026-12-01", "001602")]))
        self.transport.add(r"/publicAPI/v1/timeseries/data/", response(200, bls_answer()))
        self.transport.add(r"/v3/mapping", response(200, [{"warning": "No identifier found."}]))
        self.service = AcquisitionService(Settings(Path(self._tmp.name)), MemorySecretStore(), self.transport,
                                          FakeClock(), budget=StorageBudget(10 ** 15, 0),
                                          warehouse=FakeWarehouse())

    def tearDown(self):
        self._tmp.cleanup()

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(argv), service=self.service)
        return code, out.getvalue(), err.getvalue()

    def test_cot(self):
        code, out, err = self.run_cli("cftc", "pull", "--weeks", "4")
        self.assertEqual(code, 0, out + err)
        self.assertEqual(json.loads(out)["counters"]["rows_added"], 1)
        code, out, err = self.run_cli("cftc", "show", "001602")
        self.assertEqual(code, 0, err)
        self.assertIn("WHEAT-SRW", out)
        self.assertIn("483,359", out)
        self.assertIn("non-commercial long", out)
        self.assertIn("133,438", out)
        self.assertIn("2026-12-04 20:30Z", out)
        code, out, _ = self.run_cli("cftc", "show", "999999")
        self.assertEqual(code, 1)
        code, out, _ = self.run_cli("cftc", "markets", "--search", "wheat")
        self.assertIn("001602", out)

    def test_bls_needs_the_users_acceptance(self):
        code, out, _ = self.run_cli("bls", "pull", "--series", "LNS14000000")
        self.assertEqual(code, 1)
        self.assertIn("meridian terms accept bls", out)
        code, out, _ = self.run_cli("terms", "show")
        self.assertEqual(json.loads(out)[0]["accepted"], None)
        self.assertEqual(self.run_cli("terms", "accept", "bls")[0], 0)
        code, out, err = self.run_cli("bls", "pull", "--series", "LNS14000000")
        self.assertEqual(code, 0, out + err)
        code, out, err = self.run_cli("bls", "show", "LNS14000000")
        self.assertEqual(code, 0, err)
        self.assertIn("2026-M10", out)
        self.assertEqual(self.run_cli("bls", "show", "NOSUCH1")[0], 1)
        self.assertEqual(self.run_cli("terms", "accept", "cftc")[0], 1)

    def test_keys_are_read_hidden_and_never_shown(self):
        from unittest import mock

        from meridian.platform.secrets import SecretRef

        key = "0123456789abcdef0123456789abcdef"
        with mock.patch("meridian.interfaces.cli.main.getpass.getpass", return_value=key + "\n") as prompt:
            code, out, err = self.run_cli("keys", "set", "bls")
        self.assertEqual(code, 0, err)
        self.assertIn("input hidden", prompt.call_args.args[0])
        self.assertEqual(self.service.secrets.get(SecretRef("bls", "production", "api_key")), key)
        code, out, err = self.run_cli("--json", "keys", "list")
        listed = {(k["provider"], k["item"]): k["stored"] for k in json.loads(out)}
        self.assertTrue(listed[("bls", "api_key")])
        self.assertFalse(listed[("openfigi", "api_key")])
        self.assertNotIn(key, out + err)
        with mock.patch("meridian.interfaces.cli.main.getpass.getpass", return_value="x"):
            self.assertEqual(self.run_cli("keys", "set", "etrade", "consumer_key")[0], 1)
        with mock.patch("meridian.interfaces.cli.main.getpass.getpass", return_value="   "):
            self.assertEqual(self.run_cli("keys", "set", "openfigi")[0], 1)

    def test_sec(self):
        from unittest import mock

        from tests.test_sec_edgar import AGENT, FACTS, MAIN, PAGE, TEN_K_2009, TEN_K_2023, TEN_K_A_2010, \
            columns, company_facts, submissions

        self.transport.add(MAIN, response(200, submissions(TEN_K_2023)))
        self.transport.add(PAGE, response(200, columns(TEN_K_A_2010, TEN_K_2009)))
        self.transport.add(FACTS, response(200, company_facts()))
        code, out, _ = self.run_cli("sec", "pull", "320193")
        self.assertEqual(code, 1)
        self.assertIn("meridian terms accept sec", out)
        self.run_cli("terms", "accept", "sec")
        with mock.patch("meridian.interfaces.cli.main.getpass.getpass", return_value=AGENT):
            code, out, err = self.run_cli("keys", "set", "sec")  # the item defaults to user_agent for sec
        self.assertEqual(code, 0, err)
        self.assertIn("contact e-mail", out)
        self.assertNotIn(AGENT, out)
        code, out, err = self.run_cli("sec", "pull", "320193")
        self.assertEqual(code, 0, out + err)
        code, out, err = self.run_cli("sec", "filings", "AAPL", "--form", "10-K")
        self.assertEqual(code, 0, err)
        self.assertIn("Apple Inc.  CIK 320193  AAPL", out)
        self.assertIn("0000320193-23-000106", out)
        self.assertIn("accepted 2023-11-02 22:08Z", out)
        code, out, err = self.run_cli("sec", "facts", "AAPL", "SalesRevenueNet")
        self.assertEqual(code, 0, err)
        self.assertIn("2008-09-28..2009-09-26", out)
        self.assertIn("42,905,000,000", out)
        self.assertIn("36,537,000,000", out)
        code, out, _ = self.run_cli("sec", "facts", "AAPL", "SalesRevenueNet", "--as-of", "2010-01-01T00:00:00Z")
        self.assertNotIn("42,905,000,000", out)
        self.assertEqual(self.run_cli("sec", "filings", "MSFT")[0], 1)

    def test_openfigi_and_summary(self):
        code, out, err = self.run_cli("openfigi", "map", "NOPE")
        self.assertEqual(code, 0, out + err)
        self.assertEqual(json.loads(out)["counters"]["not_found"], 1)
        code, out, _ = self.run_cli("openfigi", "show", "NOPE")
        self.assertIn("No identifier found.", out)
        self.assertEqual(self.run_cli("openfigi", "show", "IBM")[0], 1)
        self.assertEqual(self.run_cli("openfigi", "map", "US0378331005")[0], 1)
        code, out, _ = self.run_cli("--json", "data", "summary")
        self.assertEqual(json.loads(out)["figi_rows"], 1)


if __name__ == "__main__":
    unittest.main()

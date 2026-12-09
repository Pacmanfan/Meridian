"""The read-only E*TRADE account snapshot end to end, against simulated
responses: paging, normalization, validation, encrypted archiving,
idempotency, incremental history, throttling, pause and quotes."""

import json
import unittest
from urllib.parse import parse_qsl, urlsplit

from meridian.data.providers.etrade.readonly import check_read_only
from tests.fakes import ACCOUNT_ID, SENSITIVE, Harness, response


class SnapshotTest(unittest.TestCase):
    def setUp(self):
        self.h = Harness()
        self.service = self.h.service

    def tearDown(self):
        self.h.cleanup()

    def snapshot(self):
        return self.service.run_account_snapshot("etrade", "sandbox")

    def test_snapshot_reads_pages_and_archives_encrypted(self):
        job = self.snapshot()
        self.assertEqual(job["status"], "succeeded", job.get("error"))
        c = job["counters"]
        self.assertEqual((c["accounts"], c["accounts_read"], c["positions"], c["orders"], c["open_orders"],
                          c["transactions"]), (2, 1, 3, 2, 1, 3))
        # list + balance + 2 portfolio pages + 2 order pages + 2 transaction pages
        self.assertEqual(c["raw_archived"], 8)
        self.assertEqual(job["details"]["requests"], 8)
        for request in self.h.transport.requests:
            self.assertEqual(request.method, "GET")
            check_read_only(request.method, request.url)
        paths = self.h.transport.paths()
        self.assertNotIn("ClosedKeyZx9yQ", " ".join(paths), "a closed account is not read")
        orders = [r for r in self.h.transport.requests if "/orders" in r.url]
        first = dict(parse_qsl(urlsplit(orders[0].url).query))
        self.assertEqual(set(first), {"count", "fromDate", "toDate"})
        self.assertEqual(dict(parse_qsl(urlsplit(orders[1].url).query))["marker"], "m-page-2")
        validation = {v["dataset"]: v["status"] for v in job["details"]["validation"]}
        self.assertEqual(validation, {"accounts": "valid", "balances": "valid", "positions": "valid",
                                      "orders": "valid", "transactions": "valid"})

    def test_nothing_identifying_is_stored_in_clear(self):
        job = self.snapshot()
        everything = self.h.all_file_bytes()
        for value in SENSITIVE:
            self.assertNotIn(value.encode(), everything, value)
        self.assertNotIn(ACCOUNT_ID, json.dumps(job))
        manifest = (self.h.data_dir / "broker" / "etrade" / "sandbox" / "manifest.jsonl").read_text()
        entries = [json.loads(line) for line in manifest.splitlines()]
        self.assertTrue(all(e["encrypted"] for e in entries))
        self.assertTrue(all(e["licence_id"] == "etrade-account-data" for e in entries))
        self.assertEqual({e["dataset"] for e in entries},
                         {"accounts", "balances", "positions", "orders", "transactions"})
        self.assertFalse((self.h.data_dir / "archive").exists(), "account data stays out of the market archive")

    def test_snapshot_document(self):
        self.snapshot()
        doc = self.service.latest_account_snapshot("etrade", "sandbox")
        active, closed = doc["accounts"]
        self.assertEqual(active["account_number_masked"], "****0000")
        self.assertTrue(active["account_ref"].startswith("acct_"))
        self.assertNotIn("_account_id_key", active)
        self.assertEqual(active["balance"]["total_account_value"], "12345.67")
        self.assertEqual(active["balance"]["cash_buying_power"], "1000.5")
        self.assertEqual([p["symbol"] for p in active["positions"]], ["AAPL", "MSFT", "VTI"])
        self.assertEqual(active["orders"][0]["legs"][0]["symbol"], "AAPL")
        self.assertEqual(active["transactions"][0]["transaction_date"], "2025-12-07T09:33:20Z")
        self.assertEqual(closed["skipped"], "account is not active")

    def test_second_run_is_incremental_and_deduplicated(self):
        first = self.snapshot()
        blobs = lambda: [p for p in (self.h.data_dir / "broker").rglob("*.json.enc")  # noqa: E731
                         if p.parent.name != "documents"]
        count = len(blobs())
        self.h.clock.advance(86400)
        # The session ended at midnight Eastern: the holder signs in again.
        from tests.fakes import ACCESS_SECRET, ACCESS_TOKEN
        from meridian.data.providers.etrade.session import TokenPair
        self.h.tokens.save_access(TokenPair(ACCESS_TOKEN, ACCESS_SECRET), self.h.clock.now())
        self.h.transport.requests.clear()
        second = self.snapshot()
        self.assertEqual(second["status"], "succeeded")
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual(len(blobs()), count, "identical responses are not stored twice")
        orders = next(r for r in self.h.transport.requests if "/orders" in r.url)
        query = dict(parse_qsl(urlsplit(orders.url).query))
        # previous end (2026-12-08) minus the 7-day overlap
        self.assertEqual(query["fromDate"], "12012026")
        self.assertEqual(query["toDate"], "12092026")

    def test_throttling_is_absorbed(self):
        balance = r"/v1/accounts/[^/]+/balance\.json"
        from tests.fakes import BALANCE
        self.h.transport.add(balance, response(429, "", {"Retry-After": "5"}), response(200, BALANCE))
        job = self.snapshot()
        self.assertEqual(job["status"], "succeeded")
        self.assertEqual(job["details"]["throttled"], 1)
        status = self.service.provider_status("etrade", "sandbox")
        self.assertEqual(status["rate_limit"]["throttle_events"], 1)

    def test_paused_acquisition_sends_nothing(self):
        self.service.pause("etrade", "test")
        job = self.snapshot()
        self.assertEqual(job["status"], "paused")
        self.assertEqual(self.h.transport.requests, [])
        self.service.resume("etrade")
        self.assertEqual(self.snapshot()["status"], "succeeded")

    def test_not_signed_in_fails_cleanly(self):
        self.h.tokens.clear_access()
        job = self.snapshot()
        self.assertEqual(job["status"], "failed")
        self.assertIn("ReauthorizationRequired", job["error"])
        self.assertEqual(self.h.transport.requests, [])
        health = self.service.provider_status("etrade", "sandbox")
        self.assertIn("ReauthorizationRequired", health["last_failure"])
        self.assertEqual(health["session"]["status"], "absent")

    def test_invalid_response_is_reported_not_hidden(self):
        self.h.transport.add(r"/v1/accounts/[^/]+/balance\.json", response(200, {"Unexpected": {}}))
        job = self.snapshot()
        self.assertEqual(job["status"], "succeeded")
        validation = {v["dataset"]: v for v in job["details"]["validation"]}
        self.assertEqual(validation["balances"]["status"], "invalid")
        entries = [json.loads(line) for line in
                   (self.h.data_dir / "broker/etrade/sandbox/manifest.jsonl").read_text().splitlines()]
        self.assertIn("invalid", {e["validation_status"] for e in entries if e["dataset"] == "balances"})

    def test_api_error_fails_job_with_redacted_message(self):
        self.h.transport.add(r"/v1/accounts/list\.json",
                             response(400, "<Error><code>100</code><message>Account key mismatch</message></Error>"))
        job = self.snapshot()
        self.assertEqual(job["status"], "failed")
        self.assertIn("E*TRADE error 100", job["error"])
        for value in SENSITIVE:
            self.assertNotIn(value, job["error"])

    def test_sandbox_html_not_found_pages_are_retried(self):
        # Observed live on 2026-12-09: about one request in five answered with a
        # server's HTML 404 page, on every endpoint; the same request then succeeded.
        from tests.fakes import ACCOUNTS
        html = response(404, "<!doctype html><title>HTTP Status 404 - Not Found</title>",
                        {"Content-Type": "text/html;charset=utf-8"})
        self.h.transport.add(r"/v1/accounts/list\.json", html, html, response(200, ACCOUNTS))
        job = self.snapshot()
        self.assertEqual(job["status"], "succeeded", job.get("error"))
        self.assertEqual(job["details"]["retries"], 2)

    def test_api_not_found_is_not_retried(self):
        self.h.transport.add(r"/v1/accounts/list\.json",
                             response(404, '{"Error": {"code": 1011, "message": "not found"}}',
                                      {"Content-Type": "application/json"}))
        job = self.snapshot()
        self.assertEqual(job["status"], "failed")
        self.assertEqual(self.h.transport.paths().count("/v1/accounts/list.json"), 1)
        self.assertIn("E*TRADE error 1011", job["error"])

    def test_sandbox_style_data_is_flagged(self):
        # The sandbox repeats one orders page under a fixed marker, ignores the
        # date filter and sends a negative dateAcquired.
        from tests.fakes import PORTFOLIO_1, PORTFOLIO_2, order
        page = {"OrdersResponse": {"marker": "12345678999", "Order": [order(601, "OPEN", "AAPL"),
                                                                        order(602, "OPEN", "MSFT")]}}
        page["OrdersResponse"]["Order"][1]["OrderDetail"][0]["placedTime"] = 123453456
        self.h.transport.add(r"/v1/accounts/[^/]+/orders\.json", response(200, page))
        bad = json.loads(json.dumps(PORTFOLIO_1))
        bad["PortfolioResponse"]["AccountPortfolio"][0]["Position"][0]["dateAcquired"] = -57600000
        self.h.transport.add(r"/v1/accounts/[^/]+/portfolio\.json",
                             lambda req: response(200, PORTFOLIO_2 if "pageNumber=2" in req.url else bad))
        job = self.snapshot()
        self.assertEqual(job["status"], "succeeded")
        validation = {v["dataset"]: v for v in job["details"]["validation"]}
        self.assertEqual(validation["orders"]["status"], "warnings")
        self.assertIn("2 duplicate orders across pages ignored", validation["orders"]["issues"])
        self.assertTrue(any("1 orders dated outside the requested window" in i
                            for i in validation["orders"]["issues"]), validation["orders"]["issues"])
        self.assertEqual(self.h.transport.paths().count(
            "/v1/accounts/dBZOKt9xDrtRSAOl4MSiiA/orders.json"), 2, "a repeated marker ends paging")
        self.assertIn("position AAPL: invalid dateAcquired", validation["positions"]["issues"])
        doc = self.service.latest_account_snapshot("etrade", "sandbox")
        self.assertIsNone(doc["accounts"][0]["positions"][0]["date_acquired"])

    def test_quotes_are_returned_but_not_archived(self):
        result = self.service.get_quotes("etrade", "sandbox", ["aapl", "zzzz"])
        self.assertFalse(result["archived"])
        self.assertEqual(result["quotes"][0]["symbol"], "AAPL")
        self.assertEqual(result["quotes"][0]["last_trade"], "230.0")
        self.assertEqual(result["messages"], ["WARNING 1019: Symbol ZZZZ not found"])
        self.assertFalse((self.h.data_dir / "broker").exists())
        self.assertIn("/v1/market/quote/AAPL,ZZZZ.json", self.h.transport.paths())

    def test_quotes_are_batched_by_25(self):
        symbols = [f"S{i}" for i in range(30)]
        self.service.get_quotes("etrade", "sandbox", symbols)
        self.assertEqual(len(self.h.transport.requests), 2)

    def test_provider_description(self):
        providers = {p["provider_id"]: p for p in self.service.list_providers()}
        self.assertEqual(set(providers), {"etrade", "cftc", "bls", "openfigi", "sec"})
        etrade = providers["etrade"]
        for provider in providers.values():  # one shape for every provider
            self.assertEqual(set(provider["rate_limit"]), {"scope", "basis", "min_interval_seconds",
                                                           "max_concurrent", "windows"})
        self.assertEqual(providers["cftc"]["rate_limit"]["windows"], [{"limit": 1000, "seconds": 86400.0}])
        self.assertEqual(etrade["provider_id"], "etrade")
        self.assertEqual(etrade["rate_limit"]["min_interval_seconds"], 2.0)
        self.assertEqual(etrade["rate_limit"]["max_concurrent"], 1)
        self.assertTrue(any("read-only" in item for item in etrade["limitations"]))

    def test_jobs_listing(self):
        job = self.snapshot()
        listed = self.service.list_jobs()
        self.assertEqual(listed[0]["id"], job["id"])
        self.assertEqual(self.service.get_job(job["id"])["status"], "succeeded")
        self.assertRegex(job["id"], r"^acq_[0-9a-f]{32}$")


if __name__ == "__main__":
    unittest.main()

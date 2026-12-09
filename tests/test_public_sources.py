"""Stage 2 public sources against simulated providers (ADR-000206): CFTC
Commitments of Traders, BLS and OpenFIGI. Answers are modelled on what the
providers documented or returned on 2026-12-09."""

import gzip
import json
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from meridian.data.archive import RawArchive
from meridian.data.licensing import LicenceTerms, Permission
from meridian.data.providers.bls import adapter as bls
from meridian.data.providers.cftc import adapter as cftc
from meridian.data.service import AcquisitionService
from meridian.platform.config import Settings
from meridian.platform.secrets import MemorySecretStore, SecretRef
from meridian.platform.storage import StorageBudget
from tests.fakes import FakeClock, FakeTransport, FakeWarehouse, response

COT_PATH = r"/resource/6dca-aqww\.json"


def cot_row(day: str, code: str, oi: int = 483359, name: str = "WHEAT-SRW - CHICAGO BOARD OF TRADE") -> dict:
    return {"id": f"{day[2:4]}{day[5:7]}{day[8:10]}{code}F", "market_and_exchange_names": name,
            "report_date_as_yyyy_mm_dd": f"{day}T00:00:00.000", "yyyy_report_week_ww": "2026 Report Week 48",
            "contract_market_name": "WHEAT-SRW", "cftc_contract_market_code": code, "cftc_market_code": "CBT",
            "open_interest_all": str(oi), "noncomm_positions_long_all": "133438",
            "noncomm_positions_short_all": "191822", "noncomm_postions_spread_all": "135861",
            "comm_positions_long_all": "180150", "comm_positions_short_all": "122364",
            "pct_of_oi_noncomm_long_all": "27.6", "change_in_open_interest_all": "-939",
            "futonly_or_combined": "FutOnly", "commodity_name": "WHEAT",
            "contract_units": "(CONTRACTS OF 5,000 BUSHELS)"}


def bls_answer(value="4.1", status="REQUEST_SUCCEEDED", message=()):
    return {"status": status, "responseTime": 120, "message": list(message), "Results": {"series": [
        {"seriesID": "LNS14000000", "data": [
            {"year": "2026", "period": "M11", "periodName": "November", "latest": "true", "value": "4.0",
             "footnotes": [{}]},
            {"year": "2026", "period": "M10", "periodName": "October", "value": value, "footnotes": [{}]},
            {"year": "2025", "period": "M10", "periodName": "October", "value": "-",
             "footnotes": [{"code": "9", "text": "Data unavailable due to the 2025 lapse in appropriations."}]},
            {"year": "2025", "period": "M13", "periodName": "Annual", "value": "4.2", "footnotes": [{}]},
        ]},
        {"seriesID": "CES0000000001", "data": [
            {"year": "2026", "period": "M11", "periodName": "November", "value": "159876", "footnotes": [{}]}]},
    ]}}


IBM = {"figi": "BBG000BLNNH6", "name": "INTL BUSINESS MACHINES CORP", "ticker": "IBM", "exchCode": "US",
       "compositeFIGI": "BBG000BLNNH6", "securityType": "Common Stock", "marketSector": "Equity",
       "shareClassFIGI": "BBG001S5S399", "securityType2": "Common Stock", "securityDescription": "IBM"}


class PublicSourceCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.settings = Settings(Path(self._tmp.name) / "data")
        self.secrets = MemorySecretStore()
        self.transport = FakeTransport()
        self.clock = FakeClock()
        self.warehouse = FakeWarehouse()
        self.service = AcquisitionService(self.settings, self.secrets, self.transport, self.clock,
                                          budget=StorageBudget(10 ** 15, 0), warehouse=self.warehouse)

    def tearDown(self):
        self._tmp.cleanup()

    def bodies(self):
        return [json.loads(r.body) for r in self.transport.requests]


class CotTest(PublicSourceCase):
    def test_pull_stores_reports_with_estimated_release_and_keeps_the_raw_answer(self):
        self.transport.add(COT_PATH, response(200, [cot_row("2026-12-01", "001602"),
                                                    cot_row("2026-12-01", "001612", 100)]))
        job = self.service.cot_pull()
        self.assertEqual(job["status"], "succeeded", job["error"])
        self.assertEqual(job["counters"]["rows_added"], 2)
        query = self.transport.query(0)
        self.assertEqual(query["$where"], "report_date_as_yyyy_mm_dd >= '2025-12-09T00:00:00'")
        self.assertEqual(query["$limit"], str(cftc.PAGE_ROWS))
        row = self.warehouse.cot[0]
        self.assertEqual(row["report_date"], date(2026, 12, 1))
        self.assertEqual(row["available_at"], "2026-12-04T20:30:00Z")  # Friday 15:30 EST
        self.assertEqual(row["available_basis"], "estimated")
        self.assertEqual(row["positions"]["noncomm_postions_spread_all"], Decimal("135861"))
        self.assertEqual(row["positions"]["pct_of_oi_noncomm_long_all"], Decimal("27.6"))
        self.assertEqual(row["attributes"]["cftc_contract_market_code"], "001602")
        self.assertNotIn("cftc_market_code", row["positions"])
        entries = RawArchive(self.settings.archive_dir / "cftc" / "production", self.clock).entries()
        self.assertEqual(len(entries), 1)
        self.assertTrue(entries[0]["compressed"])
        self.assertEqual(entries[0]["permissions"]["model_training"], "allowed")
        blob = next((self.settings.archive_dir / "cftc").rglob("*.json.gz"))
        self.assertEqual(json.loads(gzip.decompress(blob.read_bytes()))[0]["cftc_contract_market_code"], "001602")

    def test_unchanged_data_adds_nothing_and_a_revision_is_kept(self):
        self.transport.add(COT_PATH, response(200, [cot_row("2026-12-01", "001602")]))
        self.service.cot_pull(since=date(2026, 12, 1))
        job = self.service.cot_pull(since=date(2026, 12, 1))
        self.assertEqual(job["counters"]["rows_added"], 0)
        self.transport.add(COT_PATH, response(200, [cot_row("2026-12-01", "001602", oi=500000)]))
        job = self.service.cot_pull(since=date(2026, 12, 1))
        self.assertEqual(job["counters"]["rows_added"], 1)
        self.assertEqual([r["open_interest"] for r in self.warehouse.cot], [Decimal("483359"), Decimal("500000")])

    def test_paging_and_incremental_start(self):
        original = cftc.PAGE_ROWS
        cftc.PAGE_ROWS = 2
        try:
            self.transport.add(COT_PATH, response(200, [cot_row("2026-11-24", "1"), cot_row("2026-11-24", "2")]),
                               response(200, [cot_row("2026-12-01", "1")]))
            job = self.service.cot_pull()
            self.assertEqual(job["counters"]["pages"], 2)
            self.assertEqual(self.transport.query(1)["$offset"], "2")
            self.assertEqual(job["details"]["report_dates"], "2026-11-24..2026-12-01")
            self.transport.add(COT_PATH, response(200, []))
            self.service.cot_pull()
            self.assertEqual(self.transport.query(2)["$where"], "report_date_as_yyyy_mm_dd >= '2026-12-02T00:00:00'")
        finally:
            cftc.PAGE_ROWS = original

    def test_bad_rows_are_reported(self):
        bad = cot_row("2026-12-01", "001602")
        del bad["open_interest_all"]
        bad["comm_positions_long_all"] = "n/a"
        self.transport.add(COT_PATH, response(200, [bad, cot_row("2026-12-01", "001602"),
                                                    {"report_date_as_yyyy_mm_dd": "x"}, "junk"]))
        job = self.service.cot_pull()
        issues = job["details"]["validation"]["issues"]
        self.assertTrue(any("no open_interest_all" in i for i in issues), issues)
        self.assertTrue(any("1 duplicate rows" in i for i in issues), issues)
        self.assertTrue(any("without a valid report date" in i for i in issues), issues)
        self.assertTrue(any("not an object" in i for i in issues), issues)
        self.assertTrue(any("non-numeric values kept as text" in i for i in issues), issues)
        self.assertEqual(job["counters"]["rows_added"], 1)

    def test_failures_end_the_job_not_the_program(self):
        self.transport.add(COT_PATH, response(400, '{"message": "bad query"}'))
        job = self.service.cot_pull()
        self.assertEqual(job["status"], "failed")
        self.assertIn("HTTP 400", job["error"])
        self.transport.add(COT_PATH, response(200, "<html>maintenance</html>", {"Content-Type": "text/html"}))
        self.assertIn("not JSON", self.service.cot_pull()["error"])
        self.transport.add(COT_PATH, response(200, {"not": "a list"}))
        self.assertIn("expected a list", self.service.cot_pull()["error"])
        with self.assertRaises(ValueError):
            self.service.cot_pull("tff", "nonsense")

    def test_paused_and_over_budget_send_nothing(self):
        self.service.pause("cftc")
        self.assertEqual(self.service.cot_pull()["status"], "paused")
        self.service.resume("cftc")
        self.service.budget = StorageBudget(budget_bytes=1, floor_bytes=0)
        self.warehouse.cot.clear()
        (self.settings.state_dir / "x").parent.mkdir(parents=True, exist_ok=True)
        (self.settings.state_dir / "x").write_bytes(b"12")
        job = self.service.cot_pull()
        self.assertEqual(job["status"], "failed")
        self.assertIn("StorageExhausted", job["error"])
        self.assertEqual(self.transport.requests, [])

    def test_release_estimate(self):
        self.assertEqual(cftc.release_estimate(date(2026, 12, 1)), "2026-12-04T20:30:00Z")  # Friday, EST
        self.assertEqual(cftc.release_estimate(date(2026, 9, 8)), "2026-09-11T19:30:00Z")  # Labor Day before: EDT
        # every holiday-delayed release of the CFTC's 2026 schedule, from its report date
        delayed = {date(2025, 12, 30): "2026-01-05", date(2026, 6, 16): "2026-06-22",
                   date(2026, 6, 30): "2026-07-06", date(2026, 11, 10): "2026-11-16",
                   date(2026, 11, 24): "2026-11-30", date(2026, 12, 22): "2026-12-28"}
        for report_date, release in delayed.items():
            with self.subTest(report_date=report_date):
                self.assertEqual(cftc.release_estimate(report_date)[:10], release)

    def test_federal_holidays(self):
        self.assertEqual(sorted(cftc.federal_holidays(2026)), [
            date(2026, 1, 1), date(2026, 1, 19), date(2026, 2, 16), date(2026, 5, 25), date(2026, 6, 19),
            date(2026, 7, 3), date(2026, 9, 7), date(2026, 10, 12), date(2026, 11, 11), date(2026, 11, 26),
            date(2026, 12, 25)])
        self.assertIn(date(2021, 12, 31), cftc.federal_holidays(2021))  # 1 Jan 2022 was a Saturday

    def test_history_accepts_cftc_codes_only(self):
        self.assertEqual(self.service.cot_history("13874+"), [])
        for bad in ("13874", "1387'A", "abcdef1"):
            with self.assertRaises(ValueError):
                self.service.cot_history(bad)


class BlsTest(PublicSourceCase):
    PATH_V1 = r"/publicAPI/v1/timeseries/data/"
    PATH_V2 = r"/publicAPI/v2/timeseries/data/"

    def setUp(self):
        super().setUp()
        self.service.accept_terms("bls")  # in these tests the simulated user has accepted BLS's terms

    def test_nothing_is_sent_until_the_user_accepts_the_terms(self):
        (self.settings.state_dir / "terms-accepted.json").unlink()
        self.transport.add(self.PATH_V1, response(200, bls_answer()))
        status = self.service.terms_status()
        self.assertEqual([(t["provider"], t["accepted"]) for t in status], [("bls", None), ("sec", None)])
        job = self.service.bls_pull(["LNS14000000"])
        self.assertEqual(job["status"], "failed")
        self.assertIn("meridian terms accept bls", job["error"])
        self.assertEqual(self.transport.requests, [])
        (accepted,) = self.service.accept_terms("bls")
        self.assertEqual((accepted["terms_url"], accepted["accepted_at"]),
                         ("https://www.bls.gov/bls/blsterms.htm", "2026-12-08T15:00:00Z"))
        self.assertEqual(oct(self.settings.state_dir.joinpath("terms-accepted.json").stat().st_mode & 0o777),
                         "0o600")
        self.assertEqual(self.service.bls_pull(["LNS14000000"])["status"], "succeeded")
        with self.assertRaises(LookupError):
            self.service.accept_terms("cftc")  # nothing to accept: public domain, no binding terms

    def test_v1_without_key(self):
        self.transport.add(self.PATH_V1, response(200, bls_answer()))
        job = self.service.bls_pull(["LNS14000000", "CES0000000001"])
        self.assertEqual(job["status"], "succeeded", job["error"])
        self.assertEqual(job["details"]["api_version"], "v1")
        body = self.bodies()[0]
        self.assertEqual(body, {"seriesid": ["LNS14000000", "CES0000000001"], "startyear": "2017",
                                "endyear": "2026"})
        self.assertEqual(self.transport.requests[0].headers["Content-Type"], "application/json")
        self.assertEqual(job["counters"]["observations_added"], 4)
        october = next(o for o in self.warehouse.observations if o["period_code"] == "2025-M10")
        self.assertIsNone(october["value"])
        self.assertEqual(october["value_marker"], "-")
        self.assertEqual(october["footnotes"][0]["code"], "9")
        self.assertEqual(october["available_basis"], "observed")
        self.assertEqual(self.warehouse.series[("bls", "LNS14000000")]["title"],
                         "Unemployment rate, seasonally adjusted")
        self.assertTrue(any("averaged periods" in i for v in job["details"]["validation"] for i in v["issues"]))

    def test_revisions_become_new_rows(self):
        self.transport.add(self.PATH_V1, response(200, bls_answer("4.1")))
        self.service.bls_pull(["LNS14000000"])
        self.assertEqual(self.service.bls_pull(["LNS14000000"])["counters"]["observations_added"], 0)
        self.transport.add(self.PATH_V1, response(200, bls_answer("4.2")))
        self.assertEqual(self.service.bls_pull(["LNS14000000"])["counters"]["observations_added"], 1)
        october = [o["value"] for o in self.warehouse.observations if o["period_code"] == "2026-M10"]
        self.assertEqual(october, [Decimal("4.1"), Decimal("4.2")])

    def test_v2_with_key_keeps_the_key_out_of_everything_stored(self):
        key = "k" * 32
        self.secrets.set(SecretRef("bls", "production", "api_key"), key)
        self.transport.add(self.PATH_V2, response(200, bls_answer()))
        job = self.service.bls_pull(["LNS14000000"], 2000, 2026)
        self.assertEqual(job["details"]["api_version"], "v2")
        self.assertEqual([b["startyear"] for b in self.bodies()], ["2000", "2020"])  # 20 years per query
        self.assertEqual(self.bodies()[0]["registrationkey"], key)
        stored = b"".join(p.read_bytes() for p in self.settings.data_dir.rglob("*") if p.is_file())
        self.assertNotIn(key.encode(), stored)
        self.assertNotIn(key, json.dumps(job))

    def test_series_are_split_per_query_limit(self):
        self.transport.add(self.PATH_V1, response(200, bls_answer()))
        ids = [f"CES{i:010d}" for i in range(30)]
        self.service.bls_pull(ids, 2026, 2026)
        self.assertEqual([len(b["seriesid"]) for b in self.bodies()], [25, 5])

    def test_refusals_and_bad_input(self):
        self.transport.add(self.PATH_V1, response(200, {"status": "REQUEST_NOT_PROCESSED", "message": [
            "Request could not be serviced, as the daily threshold for total number of requests allocated "
            "to the user has been reached."], "Results": {}}))
        job = self.service.bls_pull(["LNS14000000"])
        self.assertEqual(job["status"], "failed")
        self.assertIn("daily threshold", job["error"])
        with self.assertRaises(ValueError):
            self.service.bls_pull(["lns 1400"])
        with self.assertRaises(ValueError):
            self.service.bls_pull(["LNS14000000"], 2026, 2020)

    def test_periods(self):
        self.assertEqual(bls.period_start(2026, "M10"), date(2026, 10, 1))
        self.assertEqual(bls.period_start(2026, "Q03"), date(2026, 7, 1))
        self.assertEqual(bls.period_start(2026, "S02"), date(2026, 7, 1))
        self.assertEqual(bls.period_start(2026, "A01"), date(2026, 1, 1))
        self.assertIsNone(bls.period_start(2026, "M13"))
        self.assertIsNone(bls.period_start(2026, "Q05"))


class OpenFigiTest(PublicSourceCase):
    PATH = r"/v3/mapping"

    def answer(self, request):
        jobs = json.loads(request.body)
        return response(200, [{"data": [dict(IBM, ticker=j["idValue"])]}
                              if j["idValue"] != "NOPE" and "." not in j["idValue"]
                              else {"warning": "No identifier found."} for j in jobs])

    def test_anonymous_batches_of_ten(self):
        self.transport.add(self.PATH, self.answer)
        tickers = [f"T{i}" for i in range(11)] + ["NOPE"]
        job = self.service.figi_map(tickers)
        self.assertEqual(job["status"], "succeeded", job["error"])
        self.assertEqual([len(b) for b in self.bodies()], [10, 2])
        self.assertEqual(self.bodies()[0][0], {"idType": "TICKER", "idValue": "T0", "exchCode": "US"})
        self.assertNotIn("x-openfigi-apikey", {k.lower() for k in self.transport.requests[0].headers})
        self.assertEqual((job["counters"]["found"], job["counters"]["not_found"]), (11, 1))
        job = self.service.figi_map(["BRK.B"])
        self.assertIn("BRK.B: not found; Bloomberg writes share classes with a slash (BRK/B)",
                      job["details"]["issues"])
        self.assertEqual(self.service.figi_map(["BRK/B"])["counters"]["found"], 1)
        nope = [r for r in self.warehouse.figi if r["query"][1] == "NOPE"]
        self.assertEqual((nope[0]["result_index"], nope[0]["warning"]), (-1, "No identifier found."))
        self.assertEqual(self.service.figi_map(["T1"])["counters"]["rows_added"], 0)

    def test_key_raises_batch_size_and_stays_private(self):
        key = "f" * 36
        self.secrets.set(SecretRef("openfigi", "production", "api_key"), key)
        self.transport.add(self.PATH, self.answer)
        job = self.service.figi_map([f"T{i}" for i in range(12)])
        self.assertEqual([len(b) for b in self.bodies()], [12])
        self.assertEqual(self.transport.requests[0].headers["X-OPENFIGI-APIKEY"], key)
        self.assertNotIn(key, json.dumps(job))

    def test_errors_and_mismatched_answers(self):
        self.transport.add(self.PATH, response(200, [{"error": "Invalid idValue"}]))
        job = self.service.figi_map(["IBM"])
        self.assertEqual(job["counters"]["rows_added"], 0)
        self.assertIn("IBM: Invalid idValue", job["details"]["issues"])
        self.transport.add(self.PATH, response(200, []))
        self.assertIn("does not match", self.service.figi_map(["IBM"])["error"])

    def test_only_tickers_are_accepted(self):
        for bad in (["037833100"], ["US0378331005"], ["IB M"], []):  # Apple's CUSIP and ISIN
            with self.assertRaises(ValueError):
                self.service.figi_map(bad)
        with self.assertRaises(ValueError):
            self.service.figi_map(["IBM"], "U S")
        self.assertEqual(self.transport.requests, [])

    def test_identifier_checks(self):
        from meridian.data.providers.openfigi.adapter import looks_like_cusip, looks_like_isin
        self.assertTrue(looks_like_cusip("037833100"))
        self.assertTrue(looks_like_cusip("459200101"))  # IBM
        self.assertFalse(looks_like_cusip("037833101"))
        self.assertTrue(looks_like_isin("US0378331005"))
        self.assertFalse(looks_like_isin("US0378331006"))
        for ticker in ("IBM", "BRK.B", "BF-B", "AAPL", "GOOGL"):
            self.assertFalse(looks_like_cusip(ticker) or looks_like_isin(ticker))


class ArchiveCompressionTest(unittest.TestCase):
    def test_compressed_and_plain_entries_read_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            licence = LicenceTerms("l", "p", ("d",), "u", "b", "a", "s",
                                   permissions={"retention": Permission.ALLOWED})
            plain = RawArchive(Path(tmp), FakeClock())
            entry, _ = plain.store(job_id="j1", provider="p", environment="e", dataset="d", endpoint="GET /",
                                   request_fingerprint="f1", payload=b'{"a": 1}', licence=licence,
                                   validation_status="valid")
            packed = RawArchive(Path(tmp), FakeClock(), compress=True)
            entry2, _ = packed.store(job_id="j2", provider="p", environment="e", dataset="d", endpoint="GET /",
                                     request_fingerprint="f2", payload=b'{"b": 2}' * 100, licence=licence,
                                     validation_status="valid")
            self.assertEqual(packed.read(entry.to_dict()), b'{"a": 1}')
            self.assertEqual(packed.read(entry2.to_dict()), b'{"b": 2}' * 100)
            self.assertLess(next(Path(tmp).rglob("*.json.gz")).stat().st_size, 100)
            with self.assertRaises(ValueError):
                RawArchive(Path(tmp), FakeClock(), cipher=object(), compress=True)


if __name__ == "__main__":
    unittest.main()

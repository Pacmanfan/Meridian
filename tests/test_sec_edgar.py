"""SEC EDGAR against a simulated data.sec.gov (ADR-000207). The answers are
shaped on real responses recorded on 2026-12-09 (Apple, CIK 320193)."""

import json
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from meridian.data.providers.sec import adapter as sec
from meridian.data.public import SourceError
from meridian.data.service import AcquisitionService
from meridian.platform.config import Settings
from meridian.platform.secrets import MemorySecretStore, SecretRef
from meridian.platform.storage import StorageBudget
from tests.fakes import FakeClock, FakeTransport, FakeWarehouse, response

AGENT = "Test Operator test-operator@example.com"
TICKERS = r"/files/company_tickers\.json"
MAIN = r"/submissions/CIK0000320193\.json"
PAGE = r"/submissions/CIK0000320193-submissions-001\.json"
FACTS = r"/api/xbrl/companyfacts/CIK0000320193\.json"


def columns(*filings):
    keys = ("accessionNumber", "filingDate", "reportDate", "acceptanceDateTime", "act", "form", "fileNumber",
            "filmNumber", "items", "size", "isXBRL", "isInlineXBRL", "primaryDocument", "primaryDocDescription")
    return {k: [f.get(k, "") for f in filings] for k in keys}


TEN_K_2023 = {"accessionNumber": "0000320193-23-000106", "filingDate": "2023-11-03", "reportDate": "2023-09-30",
              "acceptanceDateTime": "2023-11-02T22:08:27.000Z", "form": "10-K", "size": 9542218, "isXBRL": 1,
              "isInlineXBRL": 1, "primaryDocument": "aapl-20230930.htm", "primaryDocDescription": "10-K"}
FORM_4 = {"accessionNumber": "0001140361-26-046868", "filingDate": "2026-12-03", "reportDate": "2026-12-01",
          "acceptanceDateTime": "2026-12-03T23:35:15.000Z", "form": "4", "isXBRL": 0, "isInlineXBRL": 0}
TEN_K_2009 = {"accessionNumber": "0001193125-09-214859", "filingDate": "2009-10-27", "reportDate": "2009-09-26",
              "acceptanceDateTime": "2009-10-27T20:05:11.000Z", "form": "10-K"}
TEN_K_A_2010 = {"accessionNumber": "0001193125-10-012091", "filingDate": "2010-01-25", "reportDate": "2009-09-26",
                "acceptanceDateTime": "2010-01-25T21:16:41.000Z", "form": "10-K/A"}


def submissions(*recent, files=("CIK0000320193-submissions-001.json",)):
    return {"cik": "0000320193", "entityType": "operating", "sic": "3571", "sicDescription": "Electronic Computers",
            "name": "Apple Inc.", "tickers": ["AAPL"], "exchanges": ["Nasdaq"], "category": "Large accelerated filer",
            "fiscalYearEnd": "0925", "stateOfIncorporation": "CA",
            "formerNames": [{"name": "APPLE COMPUTER INC", "from": "1994-01-26", "to": "2007-01-04"}],
            "filings": {"recent": columns(*recent),
                        "files": [{"name": n, "filingCount": 2, "filingFrom": "1994-01-26", "filingTo": "2015-10-07"}
                                  for n in files]}}


def fact(end, val, accn, filed, form="10-K", start=None, fy=2009, fp="FY", frame=None):
    item = {"end": end, "val": val, "accn": accn, "fy": fy, "fp": fp, "form": form, "filed": filed}
    if start:
        item["start"] = start
    if frame:
        item["frame"] = frame
    return item


def company_facts():
    revenue = [
        fact("2009-09-26", 36537000000, "0001193125-09-214859", "2009-10-27", start="2008-09-28"),
        fact("2009-09-26", 42905000000, "0001193125-10-012091", "2010-01-25", "10-K/A", start="2008-09-28"),
        fact("2009-09-26", 42905000000, "0001193125-10-238044", "2010-10-27", start="2008-09-28", fy=2010,
             frame="CY2009"),
        fact("2009-09-26", 42905000000, "0001193125-10-238044", "2010-10-27", start="2008-09-28", fy=2010),
    ]
    return {"cik": 320193, "entityName": "Apple Inc.", "facts": {
        "dei": {"EntityCommonStockSharesOutstanding": {
            "label": "Entity Common Stock, Shares Outstanding", "description": "...",
            "units": {"shares": [fact("2023-10-20", 15550061000, "0000320193-23-000106", "2023-11-03", fy=2023)]}}},
        "us-gaap": {
            "SalesRevenueNet": {"label": "Revenues", "description": "...", "units": {"USD": revenue}},
            "Assets": {"label": "Assets", "description": "...", "units": {"USD": [
                fact("2023-09-30", 352583000000, "0000320193-23-000106", "2023-11-03", fy=2023),
                fact("2023-09-30", 352583000001, "0000320193-23-000106", "2023-11-03", fy=2023),
                fact("2023-09-30", "not a number", "0000320193-23-000106", "2023-11-03", fy=2023)]}}},
    }}


class SecCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.settings = Settings(Path(self._tmp.name))
        self.secrets = MemorySecretStore()
        self.transport = FakeTransport()
        self.clock = FakeClock()
        self.warehouse = FakeWarehouse()
        self.service = AcquisitionService(self.settings, self.secrets, self.transport, self.clock,
                                          budget=StorageBudget(10 ** 15, 0), warehouse=self.warehouse)
        self.transport.add(TICKERS, response(200, {"0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."},
                                                   "1": {"cik_str": 1067983, "ticker": "BRK-B",
                                                         "title": "BERKSHIRE HATHAWAY INC"}}))
        self.transport.add(MAIN, response(200, submissions(FORM_4, TEN_K_2023)))
        self.transport.add(PAGE, response(200, columns(TEN_K_A_2010, TEN_K_2009)))
        self.transport.add(FACTS, response(200, company_facts()))

    def tearDown(self):
        self._tmp.cleanup()

    def ready(self):
        self.service.set_key("sec", "user_agent", AGENT)
        self.service.accept_terms("sec")


class SecPreconditionsTest(SecCase):
    def test_nothing_is_sent_without_terms_or_user_agent(self):
        job = self.service.sec_pull(["AAPL"])
        self.assertEqual(job["status"], "failed")
        self.assertIn("meridian terms accept sec", job["error"])
        self.service.accept_terms("sec")
        job = self.service.sec_pull(["AAPL"])
        self.assertIn("meridian keys set sec user_agent", job["error"])
        self.assertEqual(self.transport.requests, [])

    def test_user_agent_must_be_a_name_and_an_email(self):
        self.assertEqual(sec.check_user_agent("  Sample Company Name AdminContact@example.com "),
                         "Sample Company Name AdminContact@example.com")
        for bad in ("", "nobody", "admin@example.com", "Name admin@example", "Name\r\nX: y a@example.com",
                    "Name " + "x" * 300 + " a@example.com"):
            with self.subTest(value=bad), self.assertRaises(SourceError):
                sec.check_user_agent(bad)
        with self.assertRaises(SourceError):
            self.service.set_key("sec", "user_agent", "no e-mail here")
        self.service.set_key("sec", "user_agent", AGENT)
        self.assertEqual(self.secrets.get(SecretRef("sec", "production", "user_agent")), AGENT)

    def test_bad_identifiers(self):
        for bad in ([], ["AAPL; DROP"], [str(i) for i in range(101)]):
            with self.assertRaises(ValueError):
                self.service.sec_pull(bad)


class SecPullTest(SecCase):
    def test_first_pull_reads_filings_history_and_facts(self):
        self.ready()
        job = self.service.sec_pull(["AAPL"])
        self.assertEqual(job["status"], "succeeded", job["error"])
        self.assertEqual(self.transport.paths(), ["/files/company_tickers.json", "/submissions/CIK0000320193.json",
                                                  "/submissions/CIK0000320193-submissions-001.json",
                                                  "/api/xbrl/companyfacts/CIK0000320193.json"])
        for request in self.transport.requests:
            self.assertEqual(request.headers["User-Agent"], AGENT)
            self.assertEqual(request.headers["Accept-Encoding"], "gzip")
        self.assertNotIn(AGENT, json.dumps(job))
        self.assertEqual((job["counters"]["filings_received"], job["counters"]["filings_added"]), (4, 4))
        ten_k = next(f for f in self.warehouse.filings if f["accession_number"] == "0000320193-23-000106")
        self.assertEqual((ten_k["accepted_at"], ten_k["filing_date"], ten_k["is_inline_xbrl"], ten_k["size_bytes"]),
                         ("2023-11-02T22:08:27Z", date(2023, 11, 3), True, 9542218))
        company = self.warehouse.companies[0]
        self.assertEqual((company["cik"], company["tickers"], company["fiscal_year_end"]), (320193, ["AAPL"], "0925"))

    def test_facts_keep_every_report_and_are_placed_at_acceptance(self):
        self.ready()
        job = self.service.sec_pull(["320193"])
        revenue = [f for f in self.warehouse.facts if f["tag"] == "SalesRevenueNet"]
        self.assertEqual([(f["value"], f["form"], f["available_basis"]) for f in revenue], [
            (Decimal(36537000000), "10-K", "published"), (Decimal(42905000000), "10-K/A", "published"),
            (Decimal(42905000000), "10-K", "estimated")])
        self.assertEqual(revenue[0]["available_at"], "2009-10-27T20:05:11Z")
        self.assertEqual(revenue[2]["available_at"], "2010-10-28T02:00:00Z")  # 22:00 EDT of the filing date
        self.assertEqual(revenue[0]["period_start"], date(2008, 9, 28))
        assets = sorted((f["value"], f["value_rank"]) for f in self.warehouse.facts if f["tag"] == "Assets")
        self.assertEqual(assets, [(Decimal(352583000000), 0), (Decimal(352583000001), 1)])
        issues = " | ".join(job["details"]["issues"])
        for expected in ("1 repeated facts", "1 facts reported with several values", "invalid period, value",
                         "availability estimated"):
            self.assertIn(expected, issues)
        self.assertEqual(self.warehouse.concepts[("us-gaap", "SalesRevenueNet")]["label"], "Revenues")

        # what was known before the restatement, and now
        _, before = self.service.sec_facts("AAPL", "SalesRevenueNet", as_of="2010-01-01T00:00:00Z")
        self.assertEqual((before[0]["value"], before[0]["reports"]), (Decimal(36537000000), 1))
        _, now = self.service.sec_facts("AAPL", "SalesRevenueNet")
        self.assertEqual((now[0]["value"], now[0]["first_reported"], now[0]["reports"]),
                         (Decimal(42905000000), Decimal(36537000000), 3))

    def test_later_pulls_skip_history_and_add_nothing_unchanged(self):
        self.ready()
        self.service.sec_pull(["AAPL"])
        before = len(self.transport.requests)
        job = self.service.sec_pull(["AAPL"])
        self.assertEqual(self.transport.paths()[before:], ["/files/company_tickers.json",
                                                           "/submissions/CIK0000320193.json",
                                                           "/api/xbrl/companyfacts/CIK0000320193.json"])
        self.assertEqual((job["counters"]["filings_added"], job["counters"]["facts_added"]), (0, 0))
        self.assertEqual(len(self.warehouse.companies), 1)

    def test_share_class_tickers_and_unknown_tickers(self):
        self.ready()
        berkshire = dict(submissions(TEN_K_2023, files=()), cik="0001067983", name="BERKSHIRE HATHAWAY INC",
                         tickers=["BRK-A", "BRK-B"])
        self.transport.add(r"/submissions/CIK0001067983\.json", response(200, berkshire))
        job = self.service.sec_pull(["BRK.B", "NOPE"], facts=False)
        self.assertEqual(job["status"], "succeeded", job["error"])
        self.assertEqual(job["details"]["ciks"], [1067983])
        issues = job["details"]["issues"]
        self.assertIn("BRK.B: found as BRK-B (the SEC writes share classes with a hyphen)", issues)
        self.assertIn("NOPE: not in the SEC's ticker list", issues)

    def test_refusal_pauses_sec_and_names_the_cause(self):
        self.ready()
        self.transport.add(MAIN, response(403, "<html>Undeclared Automated Tool</html>"))
        job = self.service.sec_pull(["320193"])
        self.assertEqual(job["status"], "failed")
        self.assertIn("HTTP 403", job["error"])
        self.assertIn("acquisition resume --provider sec", job["error"])
        self.assertIsNotNone(self.service.control.paused("sec"))
        sent = len(self.transport.requests)
        self.assertEqual(self.service.sec_pull(["320193"])["status"], "paused")
        self.assertEqual(len(self.transport.requests), sent)

    def test_missing_facts_and_damaged_filings(self):
        self.ready()
        self.transport.add(FACTS, response(404, "Not Found"))
        broken = submissions(TEN_K_2023, files=())
        broken["filings"]["recent"]["form"].append("10-Q")
        self.transport.add(MAIN, response(200, broken))
        job = self.service.sec_pull(["320193"])
        self.assertEqual(job["status"], "succeeded", job["error"])
        issues = " | ".join(job["details"]["issues"])
        self.assertIn("unequal length", issues)
        self.assertIn("no XBRL company facts", issues)

    def test_late_acceptance(self):
        self.assertEqual(sec.late_acceptance(date(2023, 11, 3)), "2023-11-04T02:00:00Z")  # EDT
        self.assertEqual(sec.late_acceptance(date(2026, 12, 3)), "2026-12-04T03:00:00Z")  # EST


if __name__ == "__main__":
    unittest.main()

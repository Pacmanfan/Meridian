"""The PostgreSQL warehouse (migration 0003, ADR-000206) against a real
PostgreSQL 18 server: rows are appended, unchanged rows are skipped, revisions
are kept, and the application role cannot rewrite them. Run by the
``meridian-db`` suite (see dbtest_database.py)."""

import unittest
from datetime import date
from decimal import Decimal

from meridian.data.warehouse import PostgresWarehouse
from meridian.platform.database import SUPERUSER_PASSWORD, Database, DatabaseSettings
from meridian.platform.secrets import MemorySecretStore
from tests.pgserver import ThrowawayServer

SERVER: ThrowawayServer | None = None
T1, T2 = "2026-12-09T10:00:00Z", "2026-12-10T10:00:00Z"


def setUpModule():
    global SERVER
    SERVER = ThrowawayServer().start()


def tearDownModule():
    if SERVER is not None:
        SERVER.stop()


def observation(period: str, value, marker=None, footnotes=()):
    year, month = int(period[:4]), int(period[-2:])
    return {"period_code": period, "period_start": date(year, month, 1), "value": value, "value_marker": marker,
            "vintage_start": None, "vintage_end": None, "available_at": T1, "available_basis": "observed",
            "footnotes": list(footnotes)}


def cot(day: date, code: str, oi: int):
    positions = {"open_interest_all": Decimal(oi), "noncomm_positions_long_all": Decimal(10),
                 "pct_of_oi_noncomm_long_all": Decimal("27.6")}
    return {"report_type": "legacy", "variant": "futures_only", "report_date": day, "contract_market_code": code,
            "market_and_exchange_names": f"MARKET {code} - EXCHANGE", "commodity_name": "WHEAT",
            "open_interest": Decimal(oi), "positions": positions, "attributes": {"id": f"x{code}"},
            "available_at": "2026-12-04T20:30:00Z", "available_basis": "estimated"}


class WarehouseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        store = MemorySecretStore({SUPERUSER_PASSWORD: SERVER.password})
        cls.db = Database(DatabaseSettings(port=SERVER.port, name="meridian_warehouse"), store)
        cls.db.ensure_passwords()
        cls.db.bootstrap()
        cls.db.migrate()
        cls.wh = PostgresWarehouse(cls.db)

    def test_observations_skip_unchanged_and_keep_revisions(self):
        sid = self.wh.ensure_series("bls", "LNS14000000", "bls-public-domain", "Unemployment rate", "monthly",
                                    "percent", "SA", {"labels_by": "meridian"})
        self.assertEqual(self.wh.ensure_series("bls", "LNS14000000", "bls-public-domain"), sid)
        rows = [observation("2026-10", Decimal("4.1")), observation("2026-11", Decimal("4.0")),
                observation("2025-10", None, "-", [{"code": "9", "text": "lapse"}])]
        kw = {"job_id": "j1", "raw_address": "sha256:a"}
        self.assertEqual(self.wh.add_observations(sid, rows, observed_at=T1, **kw), 3)
        self.assertEqual(self.wh.add_observations(sid, rows, observed_at=T2, **kw), 0)
        revised = [observation("2026-10", Decimal("4.2")), observation("2026-11", Decimal("4.0"))]
        self.assertEqual(self.wh.add_observations(sid, revised, observed_at=T2, **kw), 1)
        # a change back to the first value is a revision too
        self.assertEqual(self.wh.add_observations(sid, rows[:1], observed_at=T2, **kw), 1)
        shown = self.wh.series_observations("bls", "LNS14000000")
        self.assertEqual(shown["title"], "Unemployment rate")
        by_period = {o["period_code"]: o for o in shown["observations"]}
        self.assertEqual((by_period["2026-10"]["value"], by_period["2026-10"]["versions"]), (Decimal("4.1"), 3))
        self.assertEqual(by_period["2025-10"]["value_marker"], "-")
        self.assertEqual([o["period_code"] for o in shown["observations"]], ["2026-11", "2026-10", "2025-10"])
        self.assertIsNone(self.wh.series_observations("bls", "NOPE"))

    def test_cot_reports(self):
        first = [cot(date(2026, 11, 24), "001602", 100), cot(date(2026, 12, 1), "001602", 110),
                 cot(date(2026, 12, 1), "067651", 5)]
        kw = {"job_id": "j2", "raw_address": "sha256:b"}
        self.assertEqual(self.wh.add_cot_reports(first, observed_at=T1, **kw), 3)
        self.assertEqual(self.wh.add_cot_reports(first, observed_at=T2, **kw), 0)
        self.assertEqual(self.wh.add_cot_reports([cot(date(2026, 12, 1), "001602", 111)], observed_at=T2, **kw), 1)
        corrected = dict(cot(date(2026, 12, 1), "067651", 5), available_at="2026-12-07T20:30:00Z")
        self.assertEqual(self.wh.add_cot_reports([corrected], observed_at=T2, **kw), 1)  # new release estimate
        self.assertEqual(self.wh.latest_cot_date("legacy", "futures_only"), date(2026, 12, 1))
        self.assertIsNone(self.wh.latest_cot_date("tff", "combined"))
        history = self.wh.cot_reports("legacy", "futures_only", "001602")
        self.assertEqual([(r["report_date"], r["open_interest"]) for r in history],
                         [(date(2026, 12, 1), Decimal(111)), (date(2026, 11, 24), Decimal(100))])
        self.assertEqual(history[0]["positions"]["pct_of_oi_noncomm_long_all"], 27.6)
        markets = self.wh.cot_markets("legacy", "futures_only", "067")
        self.assertEqual([(m["contract_market_code"], m["reports"]) for m in markets], [("067651", 1)])

    def test_figi_answers_are_snapshots(self):
        ibm = {"figi": "BBG000BLNNH6", "composite_figi": "BBG000BLNNH6", "share_class_figi": "BBG001S5S399",
               "ticker": "IBM", "exch_code": "US", "name": "INTL BUSINESS MACHINES CORP",
               "security_type": "Common Stock", "security_type2": "Common Stock", "market_sector": "Equity",
               "security_description": "IBM"}
        query = {"id_type": "TICKER", "id_value": "IBM", "exch_code": "US"}
        kw = {"job_id": "j3", "raw_address": "sha256:c"}
        self.assertEqual(self.wh.add_figi_answer(query, [ibm], None, observed_at=T1, **kw), 1)
        self.assertEqual(self.wh.add_figi_answer(query, [ibm], None, observed_at=T2, **kw), 0)
        self.assertEqual(self.wh.figi_answer("TICKER", "IBM", "US")[0]["share_class_figi"], "BBG001S5S399")
        gone = {"id_type": "TICKER", "id_value": "GONE", "exch_code": "US"}
        self.assertEqual(self.wh.add_figi_answer(gone, [], "No identifier found.", observed_at=T1, **kw), 1)
        answer = self.wh.figi_answer("TICKER", "GONE", "US")
        self.assertEqual((answer[0]["result_index"], answer[0]["figi"], answer[0]["warning"]),
                         (-1, None, "No identifier found."))
        self.assertEqual(self.wh.figi_answer("TICKER", "NEVER", "US"), [])

    def test_summary_and_append_only(self):
        import psycopg

        summary = self.wh.summary()
        self.assertEqual(set(summary), {"series", "observations", "cot_rows", "cot_markets", "cot_first",
                                        "cot_last", "figi_rows"})
        with self.db.connect("owner") as conn:  # even the owner cannot rewrite facts: triggers
            for statement in ("UPDATE macro.observation SET value = 0", "DELETE FROM mkt.cot_report",
                              "TRUNCATE ref.figi_observation"):
                with self.subTest(statement=statement):
                    with self.assertRaises(psycopg.Error):
                        conn.execute(statement)
                    conn.rollback()


if __name__ == "__main__":
    unittest.main()

"""Test doubles: a controllable clock, a scripted HTTP transport and sample
E*TRADE responses shaped after E*TRADE's API reference. All identifiers and
keys below are invented for tests."""

from __future__ import annotations

import json
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from meridian.data.service import AcquisitionService
from meridian.data.providers.etrade.session import TokenPair, TokenStore
from meridian.platform.config import Settings
from meridian.platform.http import HttpRequest, HttpResponse, TransportError
from meridian.platform.secrets import MemorySecretStore, SecretRef

# 2026-12-08 15:00 UTC = 10:00 US Eastern
START = datetime(2026, 12, 8, 15, 0, tzinfo=timezone.utc).timestamp()

CONSUMER_KEY = "testconsumerkey0001"
CONSUMER_SECRET = "testconsumersecret0001"
ACCESS_TOKEN = "testaccesstoken0001"
ACCESS_SECRET = "testaccesssecret0001"
ACCOUNT_ID = "84910000"
ACCOUNT_KEY = "dBZOKt9xDrtRSAOl4MSiiA"
CLOSED_ID = "84910001"
CLOSED_KEY = "ClosedKeyZx9yQ"


class FakeClock:
    def __init__(self, now: float = START) -> None:
        self._now = now
        self.slept = 0.0

    def now(self) -> float:
        return self._now

    def sleep(self, seconds: float) -> None:
        if seconds > 0:
            self._now += seconds
            self.slept += seconds

    def advance(self, seconds: float) -> None:
        self._now += seconds


def response(status: int = 200, body: object = b"", headers: dict | None = None) -> HttpResponse:
    if isinstance(body, (dict, list)):
        body = json.dumps(body).encode()
    elif isinstance(body, str):
        body = body.encode()
    return HttpResponse(status, {k.lower(): v for k, v in (headers or {}).items()}, body)


class FakeTransport:
    """Answers by path pattern. Each route holds a list of responses (the last
    one repeats) or a function of the request."""

    def __init__(self) -> None:
        self.routes: list[tuple[re.Pattern, list | object]] = []
        self.requests: list[HttpRequest] = []

    def add(self, path_pattern: str, *responses) -> "FakeTransport":
        self.routes.insert(0, (re.compile(path_pattern), list(responses)))
        return self

    def send(self, request: HttpRequest, timeout: float) -> HttpResponse:
        self.requests.append(request)
        path = urlsplit(request.url).path
        for pattern, answers in self.routes:
            if pattern.fullmatch(path):
                if callable(answers):
                    return answers(request)
                answer = answers.pop(0) if len(answers) > 1 else answers[0]
                if isinstance(answer, Exception):
                    raise answer
                if callable(answer):
                    return answer(request)
                return answer
        return response(404, "no route")

    def paths(self) -> list[str]:
        return [urlsplit(r.url).path for r in self.requests]

    def query(self, index: int) -> dict:
        return dict(parse_qsl(urlsplit(self.requests[index].url).query))


def network_failure() -> TransportError:
    return TransportError("network failure: timeout")


# -- sample E*TRADE payloads ----------------------------------------------------------

ACCOUNTS = {"AccountListResponse": {"Accounts": {"Account": [
    {"instNo": 1, "accountId": ACCOUNT_ID, "accountIdKey": ACCOUNT_KEY, "accountMode": "MARGIN",
     "accountDesc": "Brokerage", "accountName": "", "accountType": "INDIVIDUAL",
     "institutionType": "BROKERAGE", "accountStatus": "ACTIVE", "closedDate": 0},
    {"instNo": 1, "accountId": CLOSED_ID, "accountIdKey": CLOSED_KEY, "accountMode": "CASH",
     "accountDesc": "Old", "accountName": "", "accountType": "INDIVIDUAL",
     "institutionType": "BROKERAGE", "accountStatus": "CLOSED", "closedDate": 1700000000000},
]}}}

BALANCE = {"BalanceResponse": {
    "accountId": ACCOUNT_ID, "institutionType": "BROKERAGE", "asOfDate": 1765206000000,
    "accountType": "INDIVIDUAL", "optionLevel": "LEVEL_2", "accountDescription": "Brokerage",
    "quoteMode": 0, "accountMode": "MARGIN",
    "Cash": {"fundsForOpenOrdersCash": 0, "moneyMktBalance": 120.25},
    "Computed": {"cashAvailableForInvestment": 1000.5, "cashAvailableForWithdrawal": 900.5,
                 "netCash": 1000.5, "cashBalance": 1000.5, "cashBuyingPower": 1000.5,
                 "marginBuyingPower": 2001.0, "dtCashBuyingPower": 0, "dtMarginBuyingPower": 0,
                 "marginBalance": 0, "RealTimeValues": {"totalAccountValue": 12345.67, "netMv": 11345.17}},
}}


def portfolio_page(page: int, total: int, positions: list[tuple[str, int, float]]) -> dict:
    return {"PortfolioResponse": {"AccountPortfolio": [{
        "accountId": ACCOUNT_ID, "totalPages": total, "nextPageNo": page + 1 if page < total else None,
        "Position": [
            {"positionId": 1000 + i + page * 10, "Product": {"symbol": sym, "securityType": "EQ"},
             "symbolDescription": sym, "dateAcquired": 1700000000000, "pricePaid": 10.0,
             "quantity": qty, "positionType": "LONG", "marketValue": value, "totalCost": qty * 10.0,
             "totalGain": value - qty * 10.0, "costPerShare": 10.0,
             "Quick": {"lastTrade": value / qty, "lastTradeTime": 1765206000, "quoteStatus": "DELAYED",
                       "volume": 100}}
            for i, (sym, qty, value) in enumerate(positions)
        ]}]}}


PORTFOLIO_1 = portfolio_page(1, 2, [("AAPL", 10, 2300.0), ("MSFT", 5, 2100.0)])
PORTFOLIO_2 = portfolio_page(2, 2, [("VTI", 20, 6000.0)])


def order(order_id: int, status: str, symbol: str) -> dict:
    return {"orderId": order_id, "orderType": "EQ", "OrderDetail": [{
        "placedTime": 1765190000000, "executedTime": 1765190500000 if status == "EXECUTED" else None,
        "orderValue": 100.0, "status": status, "orderTerm": "GOOD_FOR_DAY", "priceType": "LIMIT",
        "limitPrice": 10.0, "stopPrice": 0, "marketSession": "REGULAR",
        "Instrument": [{"Product": {"symbol": symbol, "securityType": "EQ"}, "symbolDescription": symbol,
                        "orderAction": "BUY", "quantityType": "QUANTITY", "orderedQuantity": 10,
                        "filledQuantity": 10 if status == "EXECUTED" else 0,
                        "averageExecutionPrice": 9.99 if status == "EXECUTED" else 0}]}]}


ORDERS_1 = {"OrdersResponse": {"marker": "m-page-2", "next": "x", "Order": [order(501, "OPEN", "AAPL")]}}
ORDERS_2 = {"OrdersResponse": {"marker": "", "Order": [order(502, "EXECUTED", "MSFT")]}}


def transaction(tid: int, ttype: str, amount: float, symbol: str | None) -> dict:
    return {"transactionId": tid, "accountId": ACCOUNT_ID, "transactionDate": 1765100000000,
            "postDate": 1765100000000, "amount": amount, "description": ttype, "transactionType": ttype,
            "brokerage": {"product": {"symbol": symbol, "securityType": "EQ"} if symbol else {},
                          "quantity": 10 if symbol else 0, "price": 9.99 if symbol else 0, "fee": 0,
                          "settlementDate": 1765300000000}}


TRANSACTIONS_1 = {"TransactionListResponse": {"Transaction": [
    transaction(9001, "Bought", -99.9, "MSFT"), transaction(9002, "Dividend", 1.25, "VTI")],
    "marker": "t-page-2", "moreTransactions": True, "transactionCount": 2, "totalCount": 3}}
TRANSACTIONS_2 = {"TransactionListResponse": {"Transaction": [
    transaction(9003, "Deposit", 500.0, None)], "moreTransactions": False, "transactionCount": 1}}

QUOTES = {"QuoteResponse": {"QuoteData": [{
    "dateTimeUTC": 1765206000, "quoteStatus": "DELAYED", "ahFlag": "false",
    "Product": {"symbol": "AAPL", "securityType": "EQ"},
    "All": {"lastTrade": 230.0, "bid": 229.9, "ask": 230.1, "high": 231.0, "low": 228.0, "open": 229.0,
            "previousClose": 228.5, "totalVolume": 1000000, "companyName": "APPLE INC"}}],
    "Messages": {"Message": [{"description": "Symbol ZZZZ not found", "code": 1019, "type": "WARNING"}]}}}

REQUEST_TOKEN_BODY = "oauth_token=testrequesttoken01&oauth_token_secret=testrequestsecret01&oauth_callback_confirmed=true"
ACCESS_TOKEN_BODY = f"oauth_token={ACCESS_TOKEN}&oauth_token_secret={ACCESS_SECRET}"


def etrade_transport() -> FakeTransport:
    t = FakeTransport()
    t.add(r"/oauth/request_token", response(200, REQUEST_TOKEN_BODY))
    t.add(r"/oauth/access_token", response(200, ACCESS_TOKEN_BODY))
    t.add(r"/oauth/renew_access_token", response(200, "Access Token has been renewed"))
    t.add(r"/oauth/revoke_access_token", response(200, "Revoked Access Token"))
    t.add(r"/v1/accounts/list\.json", response(200, ACCOUNTS))
    t.add(rf"/v1/accounts/{ACCOUNT_KEY}/balance\.json", response(200, BALANCE))
    t.add(rf"/v1/accounts/{ACCOUNT_KEY}/portfolio\.json",
          lambda req: response(200, PORTFOLIO_2 if "pageNumber=2" in req.url else PORTFOLIO_1))
    t.add(rf"/v1/accounts/{ACCOUNT_KEY}/orders\.json",
          lambda req: response(200, ORDERS_2 if "marker=" in req.url else ORDERS_1))
    t.add(rf"/v1/accounts/{ACCOUNT_KEY}/transactions\.json",
          lambda req: response(200, TRANSACTIONS_2 if "marker=" in req.url else TRANSACTIONS_1))
    t.add(r"/v1/market/quote/.+\.json", response(200, QUOTES))
    return t


def consumer_secrets() -> MemorySecretStore:
    return MemorySecretStore({
        SecretRef("etrade", "sandbox", "consumer_key"): CONSUMER_KEY,
        SecretRef("etrade", "sandbox", "consumer_secret"): CONSUMER_SECRET,
    })


class Harness:
    """A service over a temporary data directory with simulated E*TRADE."""

    def __init__(self, signed_in: bool = True) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self._tmp.name) / "data"
        self.settings = Settings(self.data_dir)
        self.clock = FakeClock()
        self.secrets = consumer_secrets()
        self.transport = etrade_transport()
        self.service = AcquisitionService(self.settings, self.secrets, self.transport, self.clock)
        self.tokens = TokenStore(self.secrets, self.settings.state_dir, "sandbox")
        if signed_in:
            self.tokens.save_access(TokenPair(ACCESS_TOKEN, ACCESS_SECRET), self.clock.now())

    def cleanup(self) -> None:
        self._tmp.cleanup()

    def all_file_bytes(self) -> bytes:
        return b"".join(p.read_bytes() for p in self.data_dir.rglob("*") if p.is_file())


SENSITIVE = (ACCOUNT_ID, ACCOUNT_KEY, CLOSED_ID, CLOSED_KEY, CONSUMER_KEY, CONSUMER_SECRET,
             ACCESS_TOKEN, ACCESS_SECRET)


class FakeWarehouse:
    """In-memory stand-in for meridian.data.warehouse.PostgresWarehouse with the
    same rule: a row is added unless it equals the latest row for its key."""

    def __init__(self) -> None:
        from meridian.data.warehouse import content_hash, json_number
        self._hash, self._number = content_hash, json_number
        self.series: dict[tuple, dict] = {}
        self.observations: list[dict] = []
        self.cot: list[dict] = []
        self.figi: list[dict] = []

    def ensure_series(self, provider, source_series_id, licence_id, title=None, frequency=None, units=None,
                      seasonal_adjustment=None, metadata=None):
        key = (provider, source_series_id)
        entry = self.series.setdefault(key, {"series_id": len(self.series) + 1})
        entry.update({"provider": provider, "source_series_id": source_series_id, "licence_id": licence_id,
                      "title": title or entry.get("title"), "units": units or entry.get("units")})
        return entry["series_id"]

    def _latest(self, rows, key_fields, row):
        matches = [r for r in rows if all(r[k] == row[k] for k in key_fields)]
        return matches[-1]["content_hash"] if matches else None

    def add_observations(self, series_id, rows, *, observed_at, job_id, raw_address):
        added = 0
        for row in rows:
            h = self._hash({k: row.get(k) for k in ("value", "value_marker", "vintage_end", "footnotes")})
            record = {**row, "series_id": series_id, "content_hash": h, "observed_at": observed_at,
                      "job_id": job_id, "raw_address": raw_address}
            if self._latest(self.observations, ("series_id", "period_code", "vintage_start"), record) != h:
                self.observations.append(record)
                added += 1
        return added

    def add_cot_reports(self, rows, *, observed_at, job_id, raw_address):
        added = 0
        for row in rows:
            positions = {k: self._number(v) for k, v in row["positions"].items()}
            h = self._hash({"p": positions, "a": row["attributes"],
                            "t": [row.get("available_at"), row.get("available_basis")]})
            record = {**row, "content_hash": h, "observed_at": observed_at, "job_id": job_id,
                      "raw_address": raw_address}
            key = ("report_type", "variant", "contract_market_code", "report_date")
            if self._latest(self.cot, key, record) != h:
                self.cot.append(record)
                added += 1
        return added

    def add_figi_answer(self, query, results, warning, *, observed_at, job_id, raw_address):
        snapshot = self._hash({"results": results, "warning": warning})
        key = (query["id_type"], query["id_value"], query.get("exch_code") or "")
        previous = [r for r in self.figi if r["query"] == key]
        if previous and previous[-1]["snapshot_hash"] == snapshot:
            return 0
        rows = [{"query": key, "result_index": i, **r} for i, r in enumerate(results)] or \
               [{"query": key, "result_index": -1, "figi": None, "warning": warning}]
        for r in rows:
            r.update(snapshot_hash=snapshot, observed_at=observed_at, job_id=job_id, raw_address=raw_address)
        self.figi.extend(rows)
        return len(rows)

    def latest_cot_date(self, report_type, variant):
        dates = [r["report_date"] for r in self.cot if (r["report_type"], r["variant"]) == (report_type, variant)]
        return max(dates) if dates else None

    # reads, shaped like PostgresWarehouse's
    def cot_reports(self, report_type, variant, code, limit=12):
        rows = [r for r in self.cot if (r["report_type"], r["variant"], r["contract_market_code"]) ==
                (report_type, variant, code)]
        latest = {r["report_date"]: r for r in rows}
        from datetime import datetime
        return [{**r, "available_at": datetime.fromisoformat(r["available_at"].replace("Z", "+00:00"))}
                for _, r in sorted(latest.items(), reverse=True)][:limit]

    def cot_markets(self, report_type, variant, search=None, limit=50):
        codes = {r["contract_market_code"]: r["market_and_exchange_names"] for r in self.cot
                 if (search or "").upper() in (r["market_and_exchange_names"] or "")}
        return [{"contract_market_code": c, "market": m} for c, m in sorted(codes.items())][:limit]

    def series_observations(self, provider, source_series_id, limit=24):
        entry = self.series.get((provider, source_series_id))
        if entry is None:
            return None
        from datetime import datetime
        rows = [o for o in self.observations if o["series_id"] == entry["series_id"]]
        latest = {o["period_code"]: o for o in rows}
        return {**entry, "observations": [
            {**o, "versions": sum(1 for r in rows if r["period_code"] == p),
             "observed_at": datetime.fromisoformat(o["observed_at"].replace("Z", "+00:00"))}
            for p, o in sorted(latest.items(), key=lambda kv: kv[1]["period_start"], reverse=True)][:limit]}

    def figi_answer(self, id_type, id_value, exch_code=""):
        rows = [r for r in self.figi if r["query"] == (id_type, id_value, exch_code)]
        return [r for r in rows if r["snapshot_hash"] == rows[-1]["snapshot_hash"]] if rows else []

    def summary(self):
        return {"series": len(self.series), "observations": len(self.observations), "cot_rows": len(self.cot),
                "figi_rows": len(self.figi)}

    # SEC EDGAR, the same rules as PostgresWarehouse
    def _sec_init(self):
        if not hasattr(self, "companies"):
            self.companies, self.filings, self.facts, self.concepts = [], [], [], {}

    def add_company_observation(self, record, *, observed_at, job_id, raw_address):
        self._sec_init()
        h = self._hash(record)
        if [c for c in self.companies if c["cik"] == record["cik"]][-1:] and \
                [c for c in self.companies if c["cik"] == record["cik"]][-1]["content_hash"] == h:
            return 0
        self.companies.append({**record, "content_hash": h, "observed_at": observed_at})
        return 1

    def add_filings(self, rows, *, observed_at, job_id, raw_address):
        self._sec_init()
        added = 0
        for row in rows:
            h = self._hash(row)
            if self._latest(self.filings, ("cik", "accession_number"), {**row, "content_hash": h}) != h:
                self.filings.append({**row, "content_hash": h, "observed_at": observed_at})
                added += 1
        return added

    def add_facts(self, rows, *, observed_at, job_id, raw_address):
        self._sec_init()
        added = 0
        key = ("cik", "taxonomy", "tag", "unit", "period_start", "period_end", "accession_number", "value_rank")
        for row in rows:
            h = self._hash({k: row.get(k) for k in ("value", "fiscal_year", "fiscal_period", "form", "filed",
                                                    "available_at", "available_basis")})
            if self._latest(self.facts, key, {**row, "content_hash": h}) != h:
                self.facts.append({**row, "content_hash": h, "observed_at": observed_at, "raw_address": raw_address})
                added += 1
        return added

    def add_concepts(self, rows):
        self._sec_init()
        for row in rows:
            self.concepts[(row["taxonomy"], row["tag"])] = row
        return len(rows)

    def filing_acceptance(self, cik):
        self._sec_init()
        return {f["accession_number"]: f["accepted_at"] for f in self.filings
                if f["cik"] == cik and f["accepted_at"]}

    def sec_company(self, identifier):
        self._sec_init()
        found = [c for c in self.companies
                 if (identifier.isdigit() and c["cik"] == int(identifier)) or identifier in c["tickers"]]
        return found[-1] if found else None

    def sec_filings(self, cik, form=None, limit=20):
        self._sec_init()
        rows = [{**f, "accepted_at": _moment(f["accepted_at"])} for f in self.filings
                if f["cik"] == cik and (form is None or f["form"] == form)]
        return sorted(rows, key=lambda f: f["filing_date"], reverse=True)[:limit]

    def sec_facts(self, cik, taxonomy, tag, unit, as_of=None, limit=20):
        self._sec_init()
        rows = [f for f in self.facts if (f["cik"], f["taxonomy"], f["tag"], f["unit"]) == (cik, taxonomy, tag, unit)
                and (as_of is None or f["available_at"] <= as_of)]
        periods = {}
        for f in sorted(rows, key=lambda f: (f["available_at"], f["accession_number"])):
            entry = periods.setdefault((f["period_start"], f["period_end"]),
                                       {"first_reported": f["value"], "accessions": set()})
            entry.update({k: f[k] for k in ("period_start", "period_end", "value", "form", "accession_number",
                                            "available_at", "available_basis")})
            entry["accessions"].add(f["accession_number"])
        out = [{**{k: v for k, v in e.items() if k != "accessions"}, "reports": len(e["accessions"]),
                "available_at": _moment(e["available_at"])} for e in periods.values()]
        return sorted(out, key=lambda e: e["period_end"], reverse=True)[:limit]


def _moment(text):
    """An ISO time as PostgreSQL returns it: a timezone-aware datetime."""
    return datetime.fromisoformat(text.replace("Z", "+00:00")) if text else None

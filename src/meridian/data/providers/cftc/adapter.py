"""CFTC Commitments of Traders through the CFTC's Public Reporting Environment
(Socrata SODA 2.1, anonymous). Research notes: ADR-000206.

* One report row per contract market and report date; ``report_date`` is the
  Tuesday the positions are as of. Reports are released three business days
  later at 15:30 US Eastern (usually Friday; a federal holiday delays them); the
  CFTC keeps release dates for 13 months only, so ``available_at`` is estimated
  by that rule (:func:`release_estimate`).
* The CFTC does not revise published reports; a changed row would still be kept
  as a new row by the warehouse.
* Field names are the provider's, typos included (``noncomm_postions_spread_all``).
"""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import quote, urlencode
from zoneinfo import ZoneInfo

from meridian.data.licensing import LicenceTerms, Permission, USES
from meridian.data.provider import DatasetDescription, ProviderDescription, ValidationReport
from meridian.data.public import (
    ENVIRONMENT, USER_AGENT, PublicContext, SourceError, archive_response, decode_json,
    describe_rate_limit, run_job)
from meridian.platform.clock import iso_utc
from meridian.platform.http import HttpClient, HttpRequest
from meridian.platform.jobs import JobRecord
from meridian.platform.ratelimit import RateLimitPolicy

PROVIDER = "cftc"
BASE = "https://publicreporting.cftc.gov/resource/{dataset}.json"
PAGE_ROWS = 2000
MAX_PAGES = 500
DEFAULT_WEEKS = 52

# Dataset identifiers of the Public Reporting Environment (verified 2026-12-09).
DATASETS = {
    ("legacy", "futures_only"): "6dca-aqww",
    ("legacy", "combined"): "jun7-fc8e",
    ("disaggregated", "futures_only"): "72hh-3qpy",
    ("disaggregated", "combined"): "kh3c-gbw2",
    ("tff", "futures_only"): "gpe5-46if",
    ("tff", "combined"): "yw9f-hn96",
    ("cit", "combined"): "4zgm-a668",
}
REPORT_TYPES = ("legacy", "disaggregated", "tff", "cit")
VARIANTS = ("futures_only", "combined")

# Text fields; every other field that parses as a number is a position or count.
_TEXT_FIELDS = {"id", "market_and_exchange_names", "report_date_as_yyyy_mm_dd", "yyyy_report_week_ww",
                "contract_market_name", "commodity_name", "commodity", "commodity_group_name",
                "commodity_subgroup_name", "contract_units", "futonly_or_combined"}

# The trader categories each report is about, as (label, long field, short field).
HEADLINE = {
    "legacy": (("non-commercial", "noncomm_positions_long_all", "noncomm_positions_short_all"),
               ("commercial", "comm_positions_long_all", "comm_positions_short_all")),
    "disaggregated": (("producer/merchant", "prod_merc_positions_long", "prod_merc_positions_short"),
                      ("swap dealer", "swap_positions_long_all", "swap__positions_short_all"),
                      ("managed money", "m_money_positions_long_all", "m_money_positions_short_all")),
    "tff": (("dealer", "dealer_positions_long_all", "dealer_positions_short_all"),
            ("asset manager", "asset_mgr_positions_long", "asset_mgr_positions_short"),
            ("leveraged funds", "lev_money_positions_long", "lev_money_positions_short")),
}
HEADLINE["cit"] = HEADLINE["legacy"]

RATE_LIMIT = RateLimitPolicy.unpublished("cftc", daily_budget=1000)
EASTERN = ZoneInfo("America/New_York")

LICENCE = LicenceTerms(
    licence_id="cftc-public-domain",
    provider=PROVIDER,
    datasets=tuple(f"cot-{r}-{v}" for r, v in DATASETS),
    terms_url="https://www.cftc.gov/WebPolicy/index.htm",
    basis=("CFTC Web Policy: \"Government information at the CFTC website is in the public domain. "
           "Public domain information may be freely distributed and copied, but it is requested that in "
           "any subsequent use the CFTC be given appropriate acknowledgement.\" Read by Meridian's agent "
           "on 2026-12-09; the user's review of these terms (decision A-5) is pending."),
    account_type="none: anonymous public API",
    subscriber_status="not applicable",
    permissions={use: Permission.ALLOWED for use in USES},
    conditions={"redistribution": "acknowledge the source: CFTC Commitments of Traders"},
    cancellation_deletion="not applicable: public domain, no subscription",
    request_limits=("none published; CFTC FAQ: 'As long as you are not overusing the API, you should be able "
                    "to use the API without a token.' Meridian: one request every two seconds, one in flight, "
                    "at most 1000 a day, pages of 2000 rows"),
    unresolved=("terms of the platform operator (Tyler Technologies / Socrata) for publicreporting.cftc.gov "
                "could not be read; the site links only the CFTC Web Policy",),
)


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    """The n-th given weekday of a month (n = -1: the last one)."""
    if n > 0:
        first = date(year, month, 1)
        return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))
    last = date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def _observed(day: date) -> date:
    return day - timedelta(days=1) if day.weekday() == 5 else day + timedelta(days=1) if day.weekday() == 6 else day


def federal_holidays(year: int) -> set[date]:
    """US federal holidays as observed (5 U.S.C. 6103); Juneteenth from 2021.
    Closures ordered ad hoc (for example by executive order) are not included."""
    days = {_observed(date(year, 1, 1)), _nth_weekday(year, 1, 0, 3), _nth_weekday(year, 2, 0, 3),
            _nth_weekday(year, 5, 0, -1), _observed(date(year, 7, 4)), _nth_weekday(year, 9, 0, 1),
            _nth_weekday(year, 10, 0, 2), _observed(date(year, 11, 11)), _nth_weekday(year, 11, 3, 4),
            _observed(date(year, 12, 25))}
    if year >= 2021:
        days.add(_observed(date(year, 6, 19)))
    if _observed(date(year + 1, 1, 1)).year == year:  # 1 January on a Saturday is observed on 31 December
        days.add(_observed(date(year + 1, 1, 1)))
    return days


def release_estimate(report_date: date) -> str:
    """When a report was most likely released: the CFTC needs three business days
    after the Tuesday it reports on and releases at 15:30 US Eastern, so a federal
    holiday in that week moves the release to the next business day. This matches
    every holiday-delayed release on the CFTC's 2026 schedule (Jan 5, Jun 22,
    Jul 6, Nov 16, Nov 30, Dec 28). Irregular events — a lapse in appropriations,
    a closure ordered ad hoc — are not modelled, hence the basis ``estimated``."""
    holidays = federal_holidays(report_date.year) | federal_holidays(report_date.year + 1)
    day, business_days = report_date, 0
    while business_days < 3:
        day += timedelta(days=1)
        if day.weekday() < 5 and day not in holidays:
            business_days += 1
    return iso_utc(datetime.combine(day, time(15, 30), tzinfo=EASTERN).timestamp())


def normalize(rows: list, report_type: str, variant: str, seen: set) -> tuple[list[dict], ValidationReport]:
    report = ValidationReport(f"cot-{report_type}-{variant}")
    records, duplicates, unparsed = [], 0, 0
    for row in rows:
        if not isinstance(row, dict):
            report.issues.append("a row that is not an object was ignored")
            continue
        raw_date, code = row.get("report_date_as_yyyy_mm_dd"), row.get("cftc_contract_market_code")
        try:
            report_date = date.fromisoformat(str(raw_date)[:10])
        except ValueError:
            report.issues.append(f"row without a valid report date ignored (contract {code})")
            continue
        if not code:
            report.issues.append(f"row without a contract market code ignored ({report_date})")
            continue
        if (report_date, code) in seen:
            duplicates += 1
            continue
        seen.add((report_date, code))
        positions, attributes = {}, {}
        for name, value in row.items():
            if name in _TEXT_FIELDS or name.endswith("_code") or value is None or isinstance(value, (dict, list)):
                attributes[name] = value
                continue
            try:
                number = Decimal(str(value).strip())
            except InvalidOperation:
                unparsed += 1
                attributes[name] = value
                continue
            if not number.is_finite():
                unparsed += 1
                attributes[name] = value
                continue
            positions[name] = number
        if variant == "futures_only" and row.get("futonly_or_combined") not in (None, "FutOnly"):
            report.issues.append(f"{code} {report_date}: futonly_or_combined is {row.get('futonly_or_combined')!r}")
        if "open_interest_all" not in positions:
            report.issues.append(f"{code} {report_date}: no open_interest_all")
        records.append({
            "report_type": report_type, "variant": variant, "report_date": report_date,
            "contract_market_code": code, "market_and_exchange_names": row.get("market_and_exchange_names"),
            "commodity_name": row.get("commodity_name"), "open_interest": positions.get("open_interest_all"),
            "positions": positions, "attributes": attributes,
            "available_at": release_estimate(report_date), "available_basis": "estimated",
        })
    if duplicates:
        report.issues.append(f"{duplicates} duplicate rows (same contract and report date) ignored")
    if unparsed:
        report.issues.append(f"{unparsed} non-numeric values kept as text")
    report.records = len(records)
    return records, report


class CftcAdapter:
    provider_id = PROVIDER
    binding_terms = ()  # terms read 2026-12-09: no acceptance-by-use clause

    def __init__(self, ctx: PublicContext) -> None:
        self._ctx = ctx

    def describe(self) -> ProviderDescription:
        return ProviderDescription(
            provider_id=PROVIDER, title="CFTC Commitments of Traders", category="public",
            environments=(ENVIRONMENT,), authentication="none (anonymous public API)",
            documentation="https://publicreporting.cftc.gov/stories/s/r4w3-av2u",
            datasets=tuple(DatasetDescription(f"cot-{r}-{v}", f"COT {r} ({v.replace('_', ' ')})", "market",
                                              LICENCE.licence_id, True,
                                              f"Socrata dataset {ident}; weekly, as of Tuesday")
                           for (r, v), ident in DATASETS.items()),
            licences=(LICENCE,),
            rate_limit=describe_rate_limit(RATE_LIMIT),
            capabilities=("cot_pull", "cot_markets", "cot_history"),
            limitations=("release times older than 13 months are estimated (Friday 15:30 Eastern)",))

    def health(self, environment: str = ENVIRONMENT) -> dict:
        return {"provider": PROVIDER, "environment": ENVIRONMENT, "authentication": "none",
                "rate_limit": self._ctx.limiter.status(RATE_LIMIT), "paused": self._ctx.control.paused(PROVIDER)}

    def pull(self, report_type: str = "legacy", variant: str = "futures_only", since: date | None = None,
             weeks: int = DEFAULT_WEEKS) -> JobRecord:
        """Fetch every report dated ``since`` or later (default: the day after the
        latest stored report, else ``weeks`` back) and store what is new."""
        dataset = DATASETS.get((report_type, variant))
        if dataset is None:
            raise ValueError(f"no COT dataset {report_type}/{variant}; known: "
                             f"{sorted(f'{r}/{v}' for r, v in DATASETS)}")

        def body(job, archive, warehouse):
            start = since
            if start is None:
                latest = warehouse.latest_cot_date(report_type, variant)
                today = datetime.fromtimestamp(self._ctx.clock.now(), EASTERN).date()
                start = latest + timedelta(days=1) if latest else today - timedelta(weeks=weeks)
            job.details = {"report_type": report_type, "variant": variant, "dataset": dataset,
                           "since": start.isoformat()}
            job.counters = {"pages": 0, "rows_received": 0, "rows_added": 0, "raw_archived": 0,
                            "raw_already_archived": 0}
            http = HttpClient(self._ctx.transport, self._ctx.limiter, RATE_LIMIT, PROVIDER, self._ctx.clock)
            seen: set = set()
            reports = []
            for page in range(MAX_PAGES):
                query = urlencode({
                    "$where": f"report_date_as_yyyy_mm_dd >= '{start.isoformat()}T00:00:00'",
                    "$order": "report_date_as_yyyy_mm_dd, cftc_contract_market_code, id",
                    "$limit": PAGE_ROWS, "$offset": page * PAGE_ROWS}, quote_via=quote)
                url = BASE.format(dataset=dataset) + "?" + query
                response = http.send(lambda: HttpRequest("GET", url, {"Accept": "application/json",
                                                                       "User-Agent": USER_AGENT}),
                                     f"GET /resource/{dataset}.json")
                rows = decode_json(response, f"COT {report_type}/{variant}")
                if not isinstance(rows, list):
                    raise SourceError(f"COT {report_type}/{variant}: expected a list of rows")
                records, report = normalize(rows, report_type, variant, seen)
                address = archive_response(archive, job, PROVIDER, f"cot-{report_type}-{variant}",
                                           f"GET /resource/{dataset}.json", query, response, LICENCE,
                                           report, sequence=page)
                job.counters["pages"] += 1
                job.counters["rows_received"] += len(rows)
                job.counters["rows_added"] += warehouse.add_cot_reports(
                    records, observed_at=self._ctx.now_iso(), job_id=job.id, raw_address=address)
                reports.append(report)
                if len(rows) < PAGE_ROWS:
                    break
            else:
                raise SourceError(f"stopped after {MAX_PAGES} pages; narrow the date range")
            job.details["validation"] = _merge(reports)
            job.details["requests"] = http.stats.requests
            job.details["retries"] = http.stats.retries
            job.details["throttled"] = http.stats.throttled
            if seen:
                dates = sorted(d for d, _ in seen)
                job.details["report_dates"] = f"{dates[0]}..{dates[-1]}"

        return run_job(self._ctx, PROVIDER, f"cot_pull_{report_type}_{variant}", body)

    def markets(self, report_type: str, variant: str, search: str | None) -> list[dict]:
        return self._ctx.warehouse().cot_markets(report_type, variant, search)

    def history(self, report_type: str, variant: str, code: str, limit: int) -> list[dict]:
        if not re.fullmatch(r"[0-9A-Z+]{6}", code):
            raise ValueError(f"not a CFTC contract market code: {code!r}")
        rows = self._ctx.warehouse().cot_reports(report_type, variant, code, limit)
        columns = HEADLINE.get(report_type, ())
        for row in rows:
            positions = row.get("positions") or {}
            row["headline"] = [{"category": label, "long": positions.get(long), "short": positions.get(short)}
                               for label, long, short in columns]
        return rows


def _merge(reports: list[ValidationReport]) -> dict:
    merged = ValidationReport(reports[0].dataset if reports else "cot")
    for report in reports:
        merged.records += report.records
        merged.issues.extend(i for i in report.issues if i not in merged.issues)
    return merged.to_dict()

"""Bureau of Labor Statistics Public Data API (ADR-000206).

* Version 2 with the user's registration key (``bls/production/api_key`` in the
  keyring) when there is one; otherwise version 1, which needs no registration
  but allows 25 queries a day, 25 series and 10 years per query.
* The API returns values and footnotes only: no vintages, no release times. So
  ``available_at`` is when Meridian received a value (basis ``observed``), and
  Meridian keeps its own vintages: a value that differs from the latest stored
  one is a new row.
* BLS's terms state that "Access to or use of BLS.gov services or its content
  constitutes acceptance to this Agreement", so no request is sent until the user
  has run ``meridian terms accept bls`` (MER-ACQ-019).
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation

from meridian.data.licensing import LicenceTerms, Permission
from meridian.data.provider import DatasetDescription, ProviderDescription, ValidationReport
from meridian.data.public import (
    ENVIRONMENT, USER_AGENT, PublicContext, SourceError, archive_response, decode_json,
    describe_rate_limit, run_job)
from meridian.platform.http import HttpClient, HttpRequest
from meridian.platform.jobs import JobRecord
from meridian.platform.ratelimit import RateLimitPolicy
from meridian.platform.secrets import SecretRef

PROVIDER = "bls"
URL = "https://api.bls.gov/publicAPI/{version}/timeseries/data/"
API_KEY = SecretRef("bls", "production", "api_key")

# Published: v1 25 queries a day, v2 500; both "50 requests per 10 seconds".
RATE_LIMITS = {
    "v1": RateLimitPolicy.from_published("bls-v1", {"second": 5, "day": 25}),
    "v2": RateLimitPolicy.from_published("bls-v2", {"second": 5, "day": 500}),
}
QUERY_LIMITS = {"v1": {"series": 25, "years": 10}, "v2": {"series": 50, "years": 20}}

# Series identifiers verified on data.bls.gov on 2026-12-09; the titles are Meridian's labels.
STARTER_SERIES = {
    "CUSR0000SA0": ("CPI-U, all items, seasonally adjusted", "monthly", "index 1982-84=100", "SA"),
    "CUSR0000SA0L1E": ("CPI-U, all items less food and energy, seasonally adjusted", "monthly",
                       "index 1982-84=100", "SA"),
    "WPSFD4": ("PPI final demand, seasonally adjusted", "monthly", "index Nov 2009=100", "SA"),
    "LNS14000000": ("Unemployment rate, seasonally adjusted", "monthly", "percent", "SA"),
    "CES0000000001": ("All employees, total nonfarm, seasonally adjusted", "monthly", "thousands", "SA"),
    "CES0500000003": ("Average hourly earnings, total private, seasonally adjusted", "monthly", "dollars", "SA"),
    "PRS85006092": ("Nonfarm business labor productivity, percent change from previous quarter",
                    "quarterly", "percent", "SA"),
}

_SERIES_ID = re.compile(r"[A-Z0-9]{4,30}")

LICENCE = LicenceTerms(
    licence_id="bls-public-domain",
    provider=PROVIDER,
    datasets=("timeseries",),
    terms_url="https://www.bls.gov/bls/blsterms.htm",
    basis=("BLS data are in the public domain (https://www.bls.gov/bls/linksite.htm) and the terms say "
           "\"Data accessed through BLS.gov do not, and should not, include controls over its end use.\" "
           "The terms also say \"Access to or use of BLS.gov services or its content constitutes acceptance "
           "to this Agreement\", so the first live use is the user's decision. Read by Meridian's agent on "
           "2026-12-09; the user's review (decision A-5) is pending."),
    account_type="none (version 1) or a free registration key (version 2)",
    subscriber_status="not applicable",
    permissions={
        "retention": Permission.ALLOWED, "model_training": Permission.ALLOWED,
        "hosted_ai": Permission.ALLOWED, "local_ai": Permission.ALLOWED,
        "automated_trading": Permission.ALLOWED, "non_display": Permission.ALLOWED,
        "derived_data": Permission.CONDITIONAL, "redistribution": Permission.CONDITIONAL,
    },
    conditions={
        "derived_data": ("do not present modified or derived figures as BLS data; where shown, cite BLS and "
                         "the retrieval date and state that \"BLS.gov cannot vouch for the data or analyses "
                         "derived from these data after the data have been retrieved from BLS.gov\""),
        "redistribution": ("cite BLS as the source with the retrieval date, include the \"cannot vouch\" "
                           "statement, use no BLS logo"),
    },
    cancellation_deletion="not applicable: public domain, no subscription",
    request_limits=("version 1: 25 queries a day, 25 series and 10 years per query; version 2: 500 queries "
                    "a day, 50 series, 20 years; both 50 requests per 10 seconds. Meridian uses half of each"),
    unresolved=("what the API answers once the daily quota is used up is not documented",
                "whether the API still lags publication by one day (a 2013 note) is unconfirmed"),
)


def period_start(year: int, period: str) -> date | None:
    """The first day of a BLS period: Mnn months, Qnn quarters, Snn half-years,
    A01 years. Averages (M13, Q05, S03) have no single period and give None."""
    kind, number = period[:1], int(period[1:]) if period[1:].isdigit() else 0
    if kind == "M" and 1 <= number <= 12:
        return date(year, number, 1)
    if kind == "Q" and 1 <= number <= 4:
        return date(year, 3 * number - 2, 1)
    if kind == "S" and number in (1, 2):
        return date(year, 1 if number == 1 else 7, 1)
    if kind == "A" and number == 1:
        return date(year, 1, 1)
    return None


def normalize(series: dict, observed_at: str) -> tuple[str, list[dict], ValidationReport]:
    series_id = str(series.get("seriesID") or "")
    report = ValidationReport(f"timeseries:{series_id}")
    records, averages = [], 0
    for item in series.get("data") or []:
        try:
            year = int(item["year"])
            period = str(item["period"])
        except (KeyError, TypeError, ValueError):
            report.issues.append("an observation without year or period was ignored")
            continue
        start = period_start(year, period)
        if start is None:
            averages += 1
            continue
        raw = str(item.get("value", "")).strip()
        try:
            value = Decimal(raw)
            marker = None if value.is_finite() else raw
            value = value if value.is_finite() else None
        except InvalidOperation:
            value, marker = None, raw or "(empty)"
        footnotes = [{k: f[k] for k in ("code", "text") if f.get(k)} for f in item.get("footnotes") or []
                     if isinstance(f, dict) and (f.get("code") or f.get("text"))]
        records.append({"period_code": f"{year}-{period}", "period_start": start, "value": value,
                        "value_marker": marker, "vintage_start": None, "vintage_end": None,
                        "available_at": observed_at, "available_basis": "observed", "footnotes": footnotes})
    if averages:
        report.issues.append(f"{averages} averaged periods (M13, Q05, S03) not stored")
    markers = sum(1 for r in records if r["value"] is None)
    if markers:
        report.issues.append(f"{markers} periods without a value (marker kept)")
    report.records = len(records)
    return series_id, records, report


class BlsAdapter:
    provider_id = PROVIDER
    binding_terms = (LICENCE,)

    def __init__(self, ctx: PublicContext) -> None:
        self._ctx = ctx

    def _version(self) -> tuple[str, str | None]:
        key = self._ctx.secrets.get(API_KEY)
        return ("v2", key) if key else ("v1", None)

    def describe(self) -> ProviderDescription:
        version, _ = self._version()
        policy = RATE_LIMITS[version]
        return ProviderDescription(
            provider_id=PROVIDER, title="Bureau of Labor Statistics Public Data API", category="public",
            environments=(ENVIRONMENT,),
            authentication="none (version 1) or registration key (version 2, from the keyring)",
            documentation="https://www.bls.gov/developers/",
            datasets=(DatasetDescription("timeseries", "BLS time series (CPI, PPI, employment, ...)", "market",
                                         LICENCE.licence_id, True, "values and footnotes; no vintages"),),
            licences=(LICENCE,),
            rate_limit=describe_rate_limit(policy),
            capabilities=("bls_pull", "series"),
            limitations=("no vintages or release times from the API; revisions are recorded as Meridian "
                         "observes them", f"using API {version}"))

    def health(self, environment: str = ENVIRONMENT) -> dict:
        version, _ = self._version()
        return {"provider": PROVIDER, "environment": ENVIRONMENT, "api_version": version,
                "rate_limit": self._ctx.limiter.status(RATE_LIMITS[version]),
                "paused": self._ctx.control.paused(PROVIDER)}

    def pull(self, series_ids: list[str] | None = None, start_year: int | None = None,
             end_year: int | None = None) -> JobRecord:
        series_ids = [s.strip().upper() for s in (series_ids or list(STARTER_SERIES))]
        bad = [s for s in series_ids if not _SERIES_ID.fullmatch(s)]
        if bad:
            raise ValueError(f"not BLS series identifiers: {bad}")
        version, key = self._version()
        limits = QUERY_LIMITS[version]
        this_year = datetime.fromtimestamp(self._ctx.clock.now(), timezone.utc).year
        end = end_year or this_year
        start = start_year or end - limits["years"] + 1
        if start > end:
            raise ValueError("start year after end year")

        def body(job, archive, warehouse):
            job.details = {"api_version": version, "series": series_ids, "years": f"{start}-{end}"}
            job.counters = {"requests": 0, "series": 0, "observations_received": 0, "observations_added": 0,
                            "raw_archived": 0, "raw_already_archived": 0}
            http = HttpClient(self._ctx.transport, self._ctx.limiter, RATE_LIMITS[version], PROVIDER,
                              self._ctx.clock)
            reports, sequence = [], 0
            for first in range(start, end + 1, limits["years"]):
                last = min(end, first + limits["years"] - 1)
                for i in range(0, len(series_ids), limits["series"]):
                    chunk = series_ids[i:i + limits["series"]]
                    request = {"seriesid": chunk, "startyear": str(first), "endyear": str(last)}
                    if key:
                        request["registrationkey"] = key
                    body_bytes = json.dumps(request).encode()
                    url = URL.format(version=version)
                    response = http.send(lambda: HttpRequest(
                        "POST", url, {"Content-Type": "application/json", "Accept": "application/json",
                                      "User-Agent": USER_AGENT}, body_bytes),
                        f"POST /publicAPI/{version}/timeseries/data/")
                    job.counters["requests"] += 1
                    payload = decode_json(response, "BLS")
                    if not isinstance(payload, dict):
                        raise SourceError("BLS: answer is not an object")
                    messages = [str(m) for m in payload.get("message") or []]
                    if payload.get("status") != "REQUEST_SUCCEEDED":
                        raise SourceError(f"BLS: {payload.get('status')}: {'; '.join(messages)[:300]}")
                    observed = self._ctx.now_iso()
                    page_report = ValidationReport("timeseries", issues=messages[:20])
                    address = archive_response(archive, job, PROVIDER, "timeseries",
                                               f"POST /publicAPI/{version}/timeseries/data/",
                                               f"{','.join(chunk)}|{first}|{last}", response, LICENCE,
                                               page_report, sequence=sequence)
                    sequence += 1
                    reports.append(page_report)
                    for series in (payload.get("Results") or {}).get("series") or []:
                        series_id, records, report = normalize(series, observed)
                        reports.append(report)
                        if not series_id:
                            continue
                        title, frequency, units, adjustment = STARTER_SERIES.get(series_id, (None,) * 4)
                        pk = warehouse.ensure_series(PROVIDER, series_id, LICENCE.licence_id, title, frequency,
                                                     units, adjustment, {"labels_by": "meridian"} if title else {})
                        job.counters["series"] += 1
                        job.counters["observations_received"] += len(records)
                        job.counters["observations_added"] += warehouse.add_observations(
                            pk, records, observed_at=observed, job_id=job.id, raw_address=address)
            job.details["validation"] = [r.to_dict() for r in reports if r.issues]
            job.details["retries"] = http.stats.retries
            job.details["throttled"] = http.stats.throttled

        return run_job(self._ctx, PROVIDER, "bls_pull", body, self.binding_terms)

    def series(self, series_id: str, limit: int) -> dict | None:
        series_id = series_id.strip().upper()
        if not _SERIES_ID.fullmatch(series_id):
            raise ValueError(f"not a BLS series identifier: {series_id!r}")
        return self._ctx.warehouse().series_observations(PROVIDER, series_id, limit)

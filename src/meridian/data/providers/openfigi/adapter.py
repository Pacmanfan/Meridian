"""OpenFIGI mapping API, version 3 (ADR-000206).

Maps exchange tickers to FIGIs (instrument, composite and share-class level).
Without a key: 25 requests a minute, 10 identifiers each; with the user's key
(``openfigi/production/api_key`` in the keyring): 250 a minute, 100 each.

Only tickers are looked up. CUSIP and ISIN inputs are refused: they are CGS
data, whose storage in a database "may require" a CGS licence. A ticker is not
an identity over time (MER-DATA-006): answers are kept as dated observations in
``ref.figi_observation``, not written into the security master.
"""

from __future__ import annotations

import json
import re

from meridian.data.licensing import LicenceTerms, Permission, USES
from meridian.data.provider import DatasetDescription, ProviderDescription, ValidationReport
from meridian.data.public import (
    ENVIRONMENT, USER_AGENT, PublicContext, SourceError, archive_response, decode_json,
    describe_rate_limit, run_job)
from meridian.platform.http import HttpClient, HttpRequest
from meridian.platform.jobs import JobRecord
from meridian.platform.ratelimit import RateLimitPolicy
from meridian.platform.secrets import SecretRef

PROVIDER = "openfigi"
URL = "https://api.openfigi.com/v3/mapping"
API_KEY = SecretRef("openfigi", "production", "api_key")
RATE_LIMITS = {
    "anonymous": RateLimitPolicy.from_published("openfigi", {"minute": 25}),
    "key": RateLimitPolicy.from_published("openfigi-key", {"minute": 250}),
}
JOBS_PER_REQUEST = {"anonymous": 10, "key": 100}
ID_TYPES = ("TICKER",)
_TICKER = re.compile(r"[A-Z0-9][A-Z0-9./\-]{0,15}")
_EXCHANGE = re.compile(r"[A-Z0-9]{1,4}")
_FIELDS = {"figi": "figi", "compositeFIGI": "composite_figi", "shareClassFIGI": "share_class_figi",
           "ticker": "ticker", "exchCode": "exch_code", "name": "name", "securityType": "security_type",
           "securityType2": "security_type2", "marketSector": "market_sector",
           "securityDescription": "security_description"}

LICENCE = LicenceTerms(
    licence_id="openfigi-open-data",
    provider=PROVIDER,
    datasets=("mapping",),
    terms_url="https://www.openfigi.com/docs/terms-of-service",
    basis=("OpenFIGI Terms of Service (2018-11-27) section 1: Bloomberg \"hereby dedicates FIGI Identifiers to "
           "the public domain\"; FAQ: \"There is no cost recovery, licensing or re-use restrictions or hidden "
           "fees for access, use, or redistribution of the FIGI symbology\", the metadata under the MIT "
           "licence. Read by Meridian's agent on 2026-12-09; the user's review (decision A-5) is pending."),
    account_type="none (anonymous) or a free API key",
    subscriber_status="not applicable",
    permissions={use: Permission.ALLOWED for use in USES},
    conditions={"redistribution": "do not use the FIGI or OpenFIGI marks to suggest endorsement by Bloomberg"},
    cancellation_deletion="not applicable: public domain dedication",
    request_limits=("anonymous: 25 mapping requests a minute, 10 identifiers each; with a key: 250 a minute, "
                    "100 each; Meridian uses half"),
    unresolved=("CUSIP and ISIN lookups are not offered: storing CGS identifiers may need a CGS licence",),
)


def _char_value(c: str) -> int:
    return int(c) if c.isdigit() else ord(c) - 55  # A=10 .. Z=35


def looks_like_cusip(value: str) -> bool:
    """Nine characters whose last is a valid CUSIP check digit."""
    if len(value) != 9 or not value.isalnum() or not value[-1].isdigit() or not any(c.isdigit() for c in value[:8]):
        return False
    total = 0
    for i, c in enumerate(value[:8]):
        v = _char_value(c) * (2 if i % 2 else 1)
        total += v // 10 + v % 10
    return (10 - total % 10) % 10 == int(value[-1])


def looks_like_isin(value: str) -> bool:
    """Two letters, nine characters and a valid Luhn check digit."""
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", value):
        return False
    digits = "".join(str(_char_value(c)) for c in value)
    total = 0
    for i, d in enumerate(reversed(digits)):
        v = int(d) * (2 if i % 2 else 1)
        total += v // 10 + v % 10
    return total % 10 == 0


def normalize(job: dict, answer: object) -> tuple[list[dict], str | None, ValidationReport]:
    report = ValidationReport("mapping")
    if not isinstance(answer, dict):
        report.issues.append(f"{job['idValue']}: answer is not an object")
        report.fatal = True
        return [], None, report
    if "error" in answer:
        report.issues.append(f"{job['idValue']}: {answer['error']}")
        report.fatal = True
        return [], None, report
    if "warning" in answer and not answer.get("data"):
        if "." in job["idValue"]:
            report.issues.append(f"{job['idValue']}: not found; Bloomberg writes share classes with a slash "
                                 f"({job['idValue'].replace('.', '/')})")
        return [], str(answer["warning"]), report
    results = []
    for item in answer.get("data") or []:
        record = {target: item.get(source) for source, target in _FIELDS.items()}
        if not record["figi"]:
            report.issues.append(f"{job['idValue']}: a result without a FIGI was ignored")
            continue
        results.append(record)
    report.records = len(results)
    return results, None, report


class OpenFigiAdapter:
    provider_id = PROVIDER
    binding_terms = ()  # terms read 2026-12-09: no acceptance-by-use clause

    def __init__(self, ctx: PublicContext) -> None:
        self._ctx = ctx

    def _access(self) -> tuple[str, str | None]:
        key = self._ctx.secrets.get(API_KEY)
        return ("key", key) if key else ("anonymous", None)

    def describe(self) -> ProviderDescription:
        access, _ = self._access()
        policy = RATE_LIMITS[access]
        return ProviderDescription(
            provider_id=PROVIDER, title="OpenFIGI mapping API", category="public", environments=(ENVIRONMENT,),
            authentication="none, or an API key from the keyring", documentation="https://www.openfigi.com/api",
            datasets=(DatasetDescription("mapping", "Ticker to FIGI mappings", "reference", LICENCE.licence_id,
                                         True, "dated observations; tickers only"),),
            licences=(LICENCE,),
            rate_limit=describe_rate_limit(policy),
            capabilities=("figi_map", "figi_show"),
            limitations=("tickers only; no CUSIP or ISIN", f"access: {access}"))

    def health(self, environment: str = ENVIRONMENT) -> dict:
        access, _ = self._access()
        return {"provider": PROVIDER, "environment": ENVIRONMENT, "access": access,
                "rate_limit": self._ctx.limiter.status(RATE_LIMITS[access]),
                "paused": self._ctx.control.paused(PROVIDER)}

    @staticmethod
    def _check(values: list[str], exch_code: str) -> list[str]:
        cleaned = [v.strip().upper() for v in values]
        bad = [v for v in cleaned if not _TICKER.fullmatch(v)]
        if bad or not cleaned:
            raise ValueError(f"not valid tickers: {bad or values}")
        cgs = [v for v in cleaned if looks_like_cusip(v) or looks_like_isin(v)]
        if cgs:
            raise ValueError(f"{cgs}: CUSIP or ISIN identifiers are not looked up (CGS licence); use tickers")
        if not _EXCHANGE.fullmatch(exch_code):
            raise ValueError(f"not a valid exchange code: {exch_code!r}")
        return list(dict.fromkeys(cleaned))

    def map(self, tickers: list[str], exch_code: str = "US") -> JobRecord:
        tickers = self._check(tickers, exch_code.upper())
        exch_code = exch_code.upper()
        access, key = self._access()
        per_request = JOBS_PER_REQUEST[access]

        def body(job, archive, warehouse):
            job.details = {"access": access, "exchange": exch_code, "tickers": len(tickers)}
            job.counters = {"requests": 0, "found": 0, "not_found": 0, "rows_added": 0, "raw_archived": 0,
                            "raw_already_archived": 0}
            http = HttpClient(self._ctx.transport, self._ctx.limiter, RATE_LIMITS[access], PROVIDER,
                              self._ctx.clock)
            headers = {"Content-Type": "application/json", "Accept": "application/json", "User-Agent": USER_AGENT}
            if key:
                headers["X-OPENFIGI-APIKEY"] = key
            issues = []
            for sequence, i in enumerate(range(0, len(tickers), per_request)):
                jobs = [{"idType": "TICKER", "idValue": t, "exchCode": exch_code}
                        for t in tickers[i:i + per_request]]
                payload = json.dumps(jobs).encode()
                response = http.send(lambda: HttpRequest("POST", URL, headers, payload), "POST /v3/mapping")
                job.counters["requests"] += 1
                answers = decode_json(response, "OpenFIGI")
                if not isinstance(answers, list) or len(answers) != len(jobs):
                    raise SourceError("OpenFIGI: the answer does not match the request (one result per query)")
                normalized = [normalize(j, a) for j, a in zip(jobs, answers)]
                status = ValidationReport("mapping", issues=[x for _, _, r in normalized for x in r.issues])
                address = archive_response(archive, job, PROVIDER, "mapping", "POST /v3/mapping",
                                           json.dumps(jobs, sort_keys=True), response, LICENCE, status,
                                           sequence=sequence)
                observed = self._ctx.now_iso()
                for query, (results, warning, report) in zip(jobs, normalized):
                    issues.extend(report.issues)
                    if report.fatal:
                        continue
                    job.counters["found" if results else "not_found"] += 1
                    job.counters["rows_added"] += warehouse.add_figi_answer(
                        {"id_type": "TICKER", "id_value": query["idValue"], "exch_code": exch_code},
                        results, warning, observed_at=observed, job_id=job.id, raw_address=address)
            job.details["issues"] = issues[:50]
            job.details["retries"] = http.stats.retries
            job.details["throttled"] = http.stats.throttled

        return run_job(self._ctx, PROVIDER, "figi_map", body)

    def show(self, ticker: str, exch_code: str = "US") -> list[dict]:
        (ticker,) = self._check([ticker], exch_code.upper())
        return self._ctx.warehouse().figi_answer("TICKER", ticker, exch_code.upper())

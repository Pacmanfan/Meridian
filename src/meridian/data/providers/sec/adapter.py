"""SEC EDGAR company data through data.sec.gov (ADR-000207).

* Submissions: who the filer is (name, tickers, industry, fiscal year end) and
  every filing with its EDGAR acceptance time, which is UTC and is when the
  filing became public.
* Company facts: every XBRL fact of the filer's financial statements, one per
  filing that reported it, so original values and restatements are both kept.
  A fact is available from its filing's acceptance time (basis ``published``);
  when that is not known, from 22:00 US Eastern of its filing date (basis
  ``estimated``). That is the end of EDGAR's normal filing day, not a guaranteed
  bound: in the first live pull (Apple, Microsoft; 6,851 filings) 55 filings —
  paper filings, SEC notices and three Form 4s, none with XBRL — were accepted
  later than it, up to 112 days. Every one of the 58,662 facts had a published
  acceptance time.

Before any request two things are needed from the user (MER-ACQ-020, MER-ACQ-019):
the declared User-Agent the SEC requires — the user's or their organisation's
name and a contact e-mail, kept in the keyring (``meridian keys set sec
user_agent``, decision A-4), never a default — and their acceptance of the SEC
site terms, which say "By using this site, you are agreeing to security
monitoring and auditing" (``meridian terms accept sec``).
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import replace
from datetime import date, datetime, time, timezone
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from meridian.data.licensing import LicenceTerms, Permission, USES
from meridian.data.provider import DatasetDescription, ProviderDescription, ValidationReport
from meridian.data.public import (
    ENVIRONMENT, PublicContext, SourceError, archive_response, decode_json, describe_rate_limit, run_job)
from meridian.platform.clock import iso_utc
from meridian.platform.http import HttpClient, HttpRequest, HttpResponse
from meridian.platform.jobs import JobRecord
from meridian.platform.ratelimit import RateLimitPolicy
from meridian.platform.secrets import SecretRef

PROVIDER = "sec"
SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
SUBMISSIONS_PAGE = "https://data.sec.gov/submissions/{name}"
COMPANY_FACTS = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
COMPANY_TICKERS = "https://www.sec.gov/files/company_tickers.json"
USER_AGENT = SecretRef("sec", "production", "user_agent")
MAX_COMPANIES = 100
EASTERN = ZoneInfo("America/New_York")

# "no more than 10 requests per second, regardless of the number of machines";
# once throttled, "below the threshold for 10 minutes" before resuming.
RATE_LIMIT = replace(RateLimitPolicy.from_published("sec", {"second": 10}), default_block=600.0)

_USER_AGENT = re.compile(r"[\x21-\x7e][\x20-\x7e]{1,150}\s[\w.+-]+@[\w-]+(\.[\w-]+)+")
_ACCESSION = re.compile(r"[0-9]{10}-[0-9]{2}-[0-9]{6}")
_PAGE_NAME = re.compile(r"CIK[0-9]{10}-submissions-[0-9]{3}\.json")
_FILING_FIELDS = {
    "accessionNumber": "accession_number", "form": "form", "filingDate": "filing_date",
    "reportDate": "report_date", "acceptanceDateTime": "accepted_at", "act": "act", "fileNumber": "file_number",
    "filmNumber": "film_number", "items": "items", "size": "size_bytes", "isXBRL": "is_xbrl",
    "isInlineXBRL": "is_inline_xbrl", "primaryDocument": "primary_document",
    "primaryDocDescription": "primary_doc_description",
}

LICENCE = LicenceTerms(
    licence_id="sec-edgar-public",
    provider=PROVIDER,
    datasets=("submissions", "companyfacts", "company_tickers"),
    terms_url="https://www.sec.gov/privacy",
    basis=("SEC Website Dissemination policy: \"Information presented on sec.gov is considered public "
           "information and may be copied or further distributed by users of the web site without the SEC's "
           "permission\"; webmaster FAQ: \"All Government-created content on sec.gov and EDGAR public filing "
           "content are free to access and reuse.\" The same page says \"By using this site, you are agreeing "
           "to security monitoring and auditing\", so the first use is the user's decision. Read by Meridian's "
           "agent on 2026-12-09; the user's review (decision A-5) is pending."),
    account_type="none; a declared User-Agent naming the user and a contact e-mail is required",
    subscriber_status="not applicable",
    permissions={**{use: Permission.ALLOWED for use in USES}, "redistribution": Permission.CONDITIONAL},
    conditions={"redistribution": ("no SEC seal, logos or artwork; no impression of SEC affiliation or approval; "
                                   "\"SEC\" and \"EDGAR\" not used in a trade name, trademark or domain; cite "
                                   "the SEC as the source")},
    cancellation_deletion="not applicable: public information, no subscription",
    request_limits=("at most 10 requests a second from all of the user's machines together; above it requests "
                    "\"may be limited for a brief period\" until the rate has stayed below for 10 minutes; "
                    "undeclared automated tools are refused. Meridian: 5 a second, one at a time, 10 minutes "
                    "of silence after a throttling answer, and stop on a refusal"),
    unresolved=("SEC data sets warn they \"are not a substitute for such filings\" (a data-quality caveat, "
                "not a licence condition)",),
)


def check_user_agent(value: str | None) -> str:
    """The User-Agent the SEC asks for: a name and a contact e-mail, printable
    ASCII on one line. Meridian never makes one up."""
    if not value:
        raise SourceError("SEC needs a declared User-Agent with your (or your organisation's) name and a contact "
                          "e-mail before any request (decision A-4): run `meridian keys set sec user_agent`")
    value = value.strip()
    if len(value) > 200 or not _USER_AGENT.fullmatch(value):
        raise SourceError("the stored SEC User-Agent must be a name followed by a contact e-mail, for example "
                          "\"Sample Company Name AdminContact@example.com\"; store it again with "
                          "`meridian keys set sec user_agent`")
    return value


def late_acceptance(filed: date) -> str:
    """22:00 US Eastern of a filing date: the end of EDGAR's normal filing day.
    Electronic financial filings are accepted by then; paper filings, SEC notices
    and some Section 16 filings can be accepted later (see the module note)."""
    return iso_utc(datetime.combine(filed, time(22, 0), tzinfo=EASTERN).timestamp())


def _utc(text: str) -> str:
    moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("acceptance time without a time zone")
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_filings(cik: int, columns: dict, report: ValidationReport) -> list[dict]:
    """The columnar ``filings.recent`` object (or a history page) as rows."""
    if not isinstance(columns, dict) or "accessionNumber" not in columns:
        report.issues.append(f"CIK {cik}: filings without accession numbers")
        report.fatal = True
        return []
    count = len(columns["accessionNumber"])
    uneven = sorted(k for k, v in columns.items() if not isinstance(v, list) or len(v) != count)
    if uneven:
        report.issues.append(f"CIK {cik}: filing columns of unequal length: {uneven}")
        report.fatal = True
        return []
    rows, bad = [], 0
    for i in range(count):
        raw = {source: columns[source][i] for source in _FILING_FIELDS if source in columns}
        try:
            accession = str(raw["accessionNumber"])
            if not _ACCESSION.fullmatch(accession):
                raise ValueError(accession)
            row = {"cik": cik, "accession_number": accession, "form": str(raw.get("form") or "") or None,
                   "filing_date": date.fromisoformat(str(raw["filingDate"])),
                   "report_date": date.fromisoformat(raw["reportDate"]) if raw.get("reportDate") else None,
                   "accepted_at": _utc(raw["acceptanceDateTime"]) if raw.get("acceptanceDateTime") else None}
            if row["form"] is None:
                raise ValueError("no form")
        except (KeyError, TypeError, ValueError):
            bad += 1
            continue
        for source in ("act", "fileNumber", "filmNumber", "items", "primaryDocument", "primaryDocDescription"):
            row[_FILING_FIELDS[source]] = str(raw.get(source) or "") or None
        size = raw.get("size")
        row["size_bytes"] = int(size) if isinstance(size, (int, Decimal)) or str(size or "").isdigit() else None
        for source in ("isXBRL", "isInlineXBRL"):
            row[_FILING_FIELDS[source]] = bool(int(raw[source])) if str(raw.get(source, "")) in ("0", "1") else None
        rows.append(row)
    if bad:
        report.issues.append(f"CIK {cik}: {bad} filings without a valid accession number, form or date ignored")
    report.records += len(rows)
    return rows


def parse_company(cik: int, payload: dict) -> dict:
    former = [{k: v for k, v in item.items() if isinstance(v, (str, int))} for item in payload.get("formerNames") or []
              if isinstance(item, dict)]
    return {"cik": cik, "name": payload.get("name"), "entity_type": payload.get("entityType"),
            "sic": payload.get("sic") or None, "sic_description": payload.get("sicDescription") or None,
            "category": payload.get("category") or None, "fiscal_year_end": payload.get("fiscalYearEnd") or None,
            "state_of_incorporation": payload.get("stateOfIncorporation") or None,
            "tickers": [str(t).upper() for t in payload.get("tickers") or [] if t],
            "exchanges": [str(e) for e in payload.get("exchanges") or [] if e], "former_names": former}


def parse_facts(cik: int, payload: dict, acceptance: dict[str, str],
                report: ValidationReport) -> tuple[list[dict], list[dict]]:
    """Facts as rows (one per filer, concept, unit, period, filing and distinct
    value) and the concepts' labels."""
    facts = payload.get("facts")
    if not isinstance(facts, dict):
        report.issues.append(f"CIK {cik}: company facts without a 'facts' object")
        report.fatal = True
        return [], []
    groups: dict[tuple, dict] = defaultdict(dict)
    concepts, bad, repeated = [], 0, 0
    for taxonomy, tags in facts.items():
        for tag, concept in (tags or {}).items():
            if not isinstance(concept, dict):
                bad += 1
                continue
            concepts.append({"taxonomy": taxonomy, "tag": tag, "label": concept.get("label"),
                             "description": concept.get("description")})
            for unit, items in (concept.get("units") or {}).items():
                for item in items or []:
                    try:
                        end = date.fromisoformat(item["end"])
                        start = date.fromisoformat(item["start"]) if item.get("start") else None
                        value = Decimal(str(item["val"]))
                        accession = str(item["accn"])
                        filed = date.fromisoformat(item["filed"])
                        if not value.is_finite() or not _ACCESSION.fullmatch(accession) or (start and start > end):
                            raise ValueError
                    except (KeyError, TypeError, ValueError, InvalidOperation):
                        bad += 1
                        continue
                    key = (taxonomy, tag, unit, start, end, accession)
                    if value in groups[key]:
                        repeated += 1
                        continue
                    groups[key][value] = {"fy": item.get("fy"), "fp": item.get("fp"), "form": item.get("form"),
                                          "filed": filed}
    rows, estimated, conflicting = [], 0, 0
    for (taxonomy, tag, unit, start, end, accession), values in groups.items():
        if len(values) > 1:
            conflicting += 1
        for rank, value in enumerate(sorted(values)):
            meta = values[value]
            accepted = acceptance.get(accession)
            if accepted is None:
                estimated += 1
            rows.append({"cik": cik, "taxonomy": taxonomy, "tag": tag, "unit": unit, "period_start": start,
                         "period_end": end, "accession_number": accession, "value_rank": rank, "value": value,
                         "fiscal_year": int(meta["fy"]) if isinstance(meta["fy"], (int, Decimal)) else None,
                         "fiscal_period": meta["fp"] or None, "form": meta["form"] or None, "filed": meta["filed"],
                         "available_at": accepted or late_acceptance(meta["filed"]),
                         "available_basis": "published" if accepted else "estimated"})
    if bad:
        report.issues.append(f"CIK {cik}: {bad} facts with a missing or invalid period, value, accession or "
                             f"filing date ignored")
    if repeated:
        report.issues.append(f"CIK {cik}: {repeated} repeated facts (same period, filing and value) stored once")
    if conflicting:
        report.issues.append(f"CIK {cik}: {conflicting} facts reported with several values in one filing; each "
                             f"value kept (value_rank)")
    if estimated:
        report.issues.append(f"CIK {cik}: {estimated} facts from filings without a known acceptance time; "
                             f"availability estimated")
    report.records += len(rows)
    return rows, concepts


class SecAdapter:
    provider_id = PROVIDER
    binding_terms = (LICENCE,)

    def __init__(self, ctx: PublicContext) -> None:
        self._ctx = ctx

    def describe(self) -> ProviderDescription:
        return ProviderDescription(
            provider_id=PROVIDER, title="SEC EDGAR (data.sec.gov)", category="public", environments=(ENVIRONMENT,),
            authentication="none; declared User-Agent from the keyring (decision A-4)",
            documentation="https://www.sec.gov/edgar/sec-api-documentation",
            datasets=(DatasetDescription("submissions", "Filer details and filings with acceptance times",
                                         "reference", LICENCE.licence_id, True, "per filer"),
                      DatasetDescription("companyfacts", "XBRL financial statement facts, every filing",
                                         "fundamental", LICENCE.licence_id, True, "per filer; point in time"),
                      DatasetDescription("company_tickers", "Ticker to CIK associations", "reference",
                                         LICENCE.licence_id, True, "used to resolve tickers")),
            licences=(LICENCE,), rate_limit=describe_rate_limit(RATE_LIMIT),
            capabilities=("sec_pull", "sec_filings", "sec_facts"),
            limitations=("per-filer API only; the bulk archives (1.4-1.6 GB) are a later backfill step",
                         "XBRL APIs hold standard-taxonomy, whole-entity facts only (no extensions or segments)"))

    def health(self, environment: str = ENVIRONMENT) -> dict:
        return {"provider": PROVIDER, "environment": ENVIRONMENT,
                "user_agent_configured": bool(self._ctx.secrets.get(USER_AGENT)),
                "rate_limit": self._ctx.limiter.status(RATE_LIMIT), "paused": self._ctx.control.paused(PROVIDER)}

    def _get(self, http: HttpClient, url: str, description: str, headers: dict) -> HttpResponse:
        response = http.send(lambda: HttpRequest("GET", url, headers), description)
        if response.status == 403:
            self._ctx.control.pause(PROVIDER, "SEC refused a request (HTTP 403); check the declared User-Agent")
            raise SourceError("SEC refused the request (HTTP 403), usually because the User-Agent is not accepted "
                              "as declared. SEC requests are paused: check `meridian keys set sec user_agent`, "
                              "then `meridian acquisition resume --provider sec`. Never work around it by "
                              "changing address or identity.")
        return response

    def pull(self, identifiers: list[str], facts: bool = True, all_pages: bool | None = None) -> JobRecord:
        """Fetch filers by CIK or ticker: their filings (every history page on the
        first pull, or with ``all_pages``) and, with ``facts``, their XBRL facts."""
        wanted = [i.strip().upper() for i in identifiers if i.strip()]
        if not wanted or len(wanted) > MAX_COMPANIES:
            raise ValueError(f"give 1 to {MAX_COMPANIES} tickers or CIKs")
        bad = [i for i in wanted if not re.fullmatch(r"[0-9]{1,10}|[A-Z][A-Z0-9.\-/]{0,9}", i)]
        if bad:
            raise ValueError(f"not tickers or CIKs: {bad}")

        def body(job, archive, warehouse):
            agent = check_user_agent(self._ctx.secrets.get(USER_AGENT))
            headers = {"User-Agent": agent, "Accept": "application/json", "Accept-Encoding": "gzip"}
            http = HttpClient(self._ctx.transport, self._ctx.limiter, RATE_LIMIT, PROVIDER, self._ctx.clock)
            job.details = {"identifiers": wanted, "facts": facts, "issues": []}
            job.counters = {"requests": 0, "companies": 0, "filings_received": 0, "filings_added": 0,
                            "facts_received": 0, "facts_added": 0, "raw_archived": 0, "raw_already_archived": 0}
            issues = job.details["issues"]

            def get(url, description, dataset, key, sequence=0, missing_ok=False):
                response = self._get(http, url, description, headers)
                job.counters["requests"] += 1
                if missing_ok and response.status == 404:
                    return None, None
                payload = decode_json(response, f"SEC {description}")
                report = ValidationReport(dataset)
                address = archive_response(archive, job, PROVIDER, dataset, description, key, response, LICENCE,
                                           report, sequence)
                return payload, address

            ciks = self._resolve(wanted, get, issues)
            for cik in ciks:
                observed = self._ctx.now_iso()
                payload, address = get(SUBMISSIONS.format(cik=cik), "GET /submissions/CIK.json", "submissions",
                                       str(cik))
                if not isinstance(payload, dict):
                    raise SourceError(f"SEC submissions of CIK {cik}: not an object")
                report = ValidationReport("submissions")
                filings = parse_filings(cik, (payload.get("filings") or {}).get("recent"), report)
                first_pull = not warehouse.filing_acceptance(cik)
                kw = {"observed_at": observed, "job_id": job.id, "raw_address": address}
                warehouse.add_company_observation(parse_company(cik, payload), **kw)
                job.counters["filings_added"] += warehouse.add_filings(filings, **kw)
                job.counters["filings_received"] += len(filings)
                if all_pages or (all_pages is None and first_pull):
                    for n, page in enumerate((payload.get("filings") or {}).get("files") or []):
                        name = str((page or {}).get("name", ""))
                        if not _PAGE_NAME.fullmatch(name):
                            report.issues.append(f"CIK {cik}: history page with an unexpected name ignored")
                            continue
                        older, page_address = get(SUBMISSIONS_PAGE.format(name=name), "GET /submissions/page.json",
                                                  "submissions", name, sequence=n + 1)
                        rows = parse_filings(cik, older, report)
                        job.counters["filings_added"] += warehouse.add_filings(
                            rows, observed_at=observed, job_id=job.id, raw_address=page_address)
                        job.counters["filings_received"] += len(rows)
                issues.extend(report.issues)
                job.counters["companies"] += 1
                if not facts:
                    continue
                payload, address = get(COMPANY_FACTS.format(cik=cik), "GET /api/xbrl/companyfacts/CIK.json",
                                       "companyfacts", str(cik), missing_ok=True)
                if payload is None:
                    issues.append(f"CIK {cik}: no XBRL company facts at the SEC")
                    continue
                report = ValidationReport("companyfacts")
                rows, concepts = parse_facts(cik, payload, warehouse.filing_acceptance(cik), report)
                warehouse.add_concepts(concepts)
                job.counters["facts_received"] += len(rows)
                job.counters["facts_added"] += warehouse.add_facts(
                    rows, observed_at=self._ctx.now_iso(), job_id=job.id, raw_address=address)
                issues.extend(report.issues)
            del issues[100:]
            job.details["ciks"] = ciks
            job.details["retries"] = http.stats.retries
            job.details["throttled"] = http.stats.throttled

        return run_job(self._ctx, PROVIDER, "sec_pull", body, self.binding_terms)

    @staticmethod
    def _resolve(wanted: list[str], get, issues: list[str]) -> list[int]:
        ciks = [int(i) for i in wanted if i.isdigit()]
        tickers = [i for i in wanted if not i.isdigit()]
        if tickers:
            table, _ = get(COMPANY_TICKERS, "GET /files/company_tickers.json", "company_tickers", "all")
            if not isinstance(table, dict):
                raise SourceError("SEC company_tickers.json: not an object")
            by_ticker = {str(e.get("ticker", "")).upper(): int(e["cik_str"]) for e in table.values()
                         if isinstance(e, dict) and str(e.get("cik_str", "")).isdigit()}
            for ticker in tickers:
                spelled = [ticker, ticker.replace(".", "-").replace("/", "-")]
                found = next((by_ticker[s] for s in spelled if s in by_ticker), None)
                if found is None:
                    issues.append(f"{ticker}: not in the SEC's ticker list")
                    continue
                if found and ticker not in by_ticker:
                    issues.append(f"{ticker}: found as {spelled[1]} (the SEC writes share classes with a hyphen)")
                ciks.append(found)
        return list(dict.fromkeys(ciks))

    # -- reads --------------------------------------------------------------------

    def company(self, identifier: str) -> dict | None:
        identifier = identifier.strip().upper()
        if not re.fullmatch(r"[0-9]{1,10}|[A-Z][A-Z0-9.\-/]{0,9}", identifier):
            raise ValueError(f"not a ticker or CIK: {identifier!r}")
        warehouse = self._ctx.warehouse()
        found = warehouse.sec_company(str(int(identifier)) if identifier.isdigit() else identifier)
        if found is None and not identifier.isdigit():
            found = warehouse.sec_company(identifier.replace(".", "-").replace("/", "-"))
        return found

    def filings(self, identifier: str, form: str | None, limit: int) -> tuple[dict | None, list[dict]]:
        company = self.company(identifier)
        return company, (self._ctx.warehouse().sec_filings(company["cik"], form, limit) if company else [])

    def facts(self, identifier: str, tag: str, taxonomy: str, unit: str, as_of: str | None,
              limit: int) -> tuple[dict | None, list[dict]]:
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,200}", tag) or not re.fullmatch(r"[a-z][a-z0-9-]{0,30}",
                                                                                     taxonomy):
            raise ValueError("not an XBRL taxonomy and tag")
        company = self.company(identifier)
        if company is None:
            return None, []
        return company, self._ctx.warehouse().sec_facts(company["cik"], taxonomy, tag, unit, as_of, limit)

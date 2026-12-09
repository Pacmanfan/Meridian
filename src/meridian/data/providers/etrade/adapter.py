"""The E*TRADE provider adapter: datasets, licences, health, sign-in and the
read-only account snapshot.

Account data is archived only in the broker area (``<data>/broker/etrade/<env>``),
encrypted under the broker-data key, apart from market data. Account numbers
and account keys never appear in clear outside memory: records carry a keyed
``account_ref`` and a masked number (``****1234``).
"""

from __future__ import annotations

import json
from pathlib import Path

from meridian.data.archive import RawArchive
from meridian.data.licensing import LicenceTerms, LicenceViolation, Permission
from meridian.data.provider import DatasetDescription, ProviderDescription, ValidationReport
from meridian.data.providers.etrade import normalize
from meridian.data.providers.etrade.client import (
    ENVIRONMENTS, RATE_LIMIT, RETRY, EtradeClient, EtradeError, Page, history_window)
from meridian.data.providers.etrade.oauth import ConsumerCredentials
from meridian.data.providers.etrade.readonly import ReadOnlyTransport, ReadOnlyViolation
from meridian.data.providers.etrade.session import TokenStore, describe_times
from meridian.platform.clock import Clock, iso_utc
from meridian.platform.config import Settings, ensure_private_dir, write_private_file
from meridian.platform.control import AcquisitionControl, AcquisitionPaused
from meridian.platform.crypto import EnvelopeCipher, load_or_create_data_key
from meridian.platform.http import HttpClient, RetriesExhausted, Transport
from meridian.platform.jobs import JobRecord, JobStore
from meridian.platform.ratelimit import RateLimiter
from meridian.platform.redaction import REDACTOR, mask_identifier
from meridian.platform.secrets import SecretRef, SecretStore, SecretStoreError

PROVIDER = "etrade"
BROKER_DATA_KEY = SecretRef("meridian", "local", "broker_data_key")
DOCS = "https://apisb.etrade.com/docs/api/"
SNAPSHOT_FORMAT = 1
# Re-read this much history before the end of the previous snapshot, so late
# postings and order status changes are seen again.
HISTORY_OVERLAP_DAYS = 7

ACCOUNT_LICENCE = LicenceTerms(
    licence_id="etrade-account-data",
    provider=PROVIDER,
    datasets=("accounts", "balances", "positions", "orders", "transactions"),
    terms_url="https://developer.etrade.com",
    basis=("The account holder's own brokerage records, read through E*TRADE's API with the "
           "holder's consumer key, and kept locally and encrypted as the holder directed "
           "(docs/requirements/data-acquisition-specification.md section 12). E*TRADE's API "
           "agreement has not been reviewed; every other use stays unknown until it is."),
    account_type="individual consumer key",
    subscriber_status="unknown: not verified",
    permissions={"retention": Permission.CONDITIONAL},
    conditions={"retention": ("local storage only, encrypted under the broker-data key, apart from "
                              "market data, account identifiers replaced by keyed references, "
                              "never redistributed")},
    cancellation_deletion="unknown: E*TRADE API agreement not reviewed",
    request_limits=("none published in the API reference; Meridian uses one request every two "
                    "seconds, one in flight, at most 2000 a day"),
    unresolved=(
        "E*TRADE API agreement: terms on keeping, analysing and sharing data obtained through the API",
        "whether the holder is classified as a non-professional subscriber for market data",
    ),
)

QUOTE_LICENCE = LicenceTerms(
    licence_id="etrade-market-quotes",
    provider=PROVIDER,
    datasets=("quotes",),
    terms_url="https://apisb.etrade.com/docs/api/market/api-quote-v1.html",
    basis=("Exchange data delivered under E*TRADE's market data agreement, which has not been "
           "reviewed. Real-time quotes need that agreement; otherwise quotes are delayed "
           "(api-quote-v1). Quotes are shown, never archived, while retention is unknown."),
    account_type="individual consumer key",
    subscriber_status="unknown: not verified",
    unresolved=("market data agreement: retention, display and non-display use of quotes",),
)

DATASETS = (
    DatasetDescription("accounts", "Account list and status", "account", ACCOUNT_LICENCE.licence_id, True),
    DatasetDescription("balances", "Balances and buying power", "account", ACCOUNT_LICENCE.licence_id, True),
    DatasetDescription("positions", "Positions", "account", ACCOUNT_LICENCE.licence_id, True),
    DatasetDescription("orders", "Open orders and order history (two years)", "account",
                       ACCOUNT_LICENCE.licence_id, True),
    DatasetDescription("transactions", "Account transactions (two years)", "account",
                       ACCOUNT_LICENCE.licence_id, True),
    DatasetDescription("quotes", "Quotes, up to 25 symbols a request", "market", QUOTE_LICENCE.licence_id,
                       False, "not archived: retention unknown"),
)

_HANDLED = (EtradeError, RetriesExhausted, ReadOnlyViolation, LicenceViolation, SecretStoreError,
            AcquisitionPaused)


class EtradeAdapter:
    provider_id = PROVIDER

    def __init__(self, settings: Settings, secrets: SecretStore, transport: Transport, clock: Clock,
                 limiter: RateLimiter, control: AcquisitionControl, jobs: JobStore) -> None:
        self._settings = settings
        self._secrets = secrets
        self._transport = ReadOnlyTransport(transport)
        self._clock = clock
        self._limiter = limiter
        self._control = control
        self._jobs = jobs
        self._cipher: EnvelopeCipher | None = None

    # -- description ------------------------------------------------------------

    def describe(self) -> ProviderDescription:
        return ProviderDescription(
            provider_id=PROVIDER, title="E*TRADE", category="broker (read-only)",
            environments=tuple(ENVIRONMENTS), authentication="OAuth 1.0a with a daily user sign-in",
            documentation=DOCS, datasets=DATASETS, licences=(ACCOUNT_LICENCE, QUOTE_LICENCE),
            rate_limit={"scope": RATE_LIMIT.scope, "basis": RATE_LIMIT.basis,
                        "min_interval_seconds": RATE_LIMIT.min_interval,
                        "max_concurrent": RATE_LIMIT.max_concurrent,
                        "windows": [{"limit": c, "seconds": s} for c, s in RATE_LIMIT.windows]},
            capabilities=("credential check", "sign-in, renewal and sign-out", "account list and status",
                          "balances and buying power", "positions", "open orders and order history",
                          "transactions", "quotes"),
            limitations=(
                "read-only: no order preview, placement, change or cancellation exists in Meridian",
                "the session ends at midnight US Eastern time; the account holder signs in again daily",
                "the session goes inactive after two hours without requests; Meridian renews it",
                "no push stream; state is read by polling",
                "order and transaction history reaches back two years",
                "no trading-calendar call was found in the parts of the API reference read",
            ),
        )

    # -- plumbing -----------------------------------------------------------------

    def _environment(self, name: str):
        if name not in ENVIRONMENTS:
            raise EtradeError(f"unknown E*TRADE environment {name!r} (sandbox or production)")
        return ENVIRONMENTS[name]

    def _consumer(self, environment: str) -> ConsumerCredentials:
        key = self._secrets.get(SecretRef(PROVIDER, environment, "consumer_key"))
        secret = self._secrets.get(SecretRef(PROVIDER, environment, "consumer_secret"))
        if not key or not secret:
            raise EtradeError(f"no E*TRADE {environment} consumer key and secret in the keyring "
                              f"(or {SecretRef(PROVIDER, environment, 'consumer_key').env_var()})")
        return ConsumerCredentials(key, secret)

    def client(self, environment: str) -> EtradeClient:
        env = self._environment(environment)
        http = HttpClient(self._transport, self._limiter, RATE_LIMIT, PROVIDER, self._clock, retry=RETRY)
        tokens = TokenStore(self._secrets, self._settings.state_dir, environment)
        return EtradeClient(env, self._consumer(environment), tokens, http, self._clock)

    def _cipher_for_broker_data(self) -> EnvelopeCipher:
        if self._cipher is None:
            self._cipher = EnvelopeCipher(load_or_create_data_key(self._secrets, BROKER_DATA_KEY))
        return self._cipher

    def archive(self, environment: str) -> RawArchive:
        self._environment(environment)
        root = self._settings.broker_dir / PROVIDER / environment
        return RawArchive(root, self._clock, self._cipher_for_broker_data())

    def _state_path(self, environment: str, name: str) -> Path:
        return self._settings.state_dir / "providers" / f"{PROVIDER}-{environment}-{name}.json"

    def _read_state(self, environment: str, name: str) -> dict:
        try:
            return json.loads(self._state_path(environment, name).read_text())
        except (FileNotFoundError, ValueError):
            return {}

    def _write_state(self, environment: str, name: str, data: dict) -> None:
        path = self._state_path(environment, name)
        ensure_private_dir(path.parent)
        write_private_file(path, json.dumps(data, indent=1).encode())

    def _record_outcome(self, environment: str, error: BaseException | None) -> None:
        state = self._read_state(environment, "health")
        if error is None:
            state["last_success_at"] = iso_utc(self._clock.now())
        else:
            state["last_failure_at"] = iso_utc(self._clock.now())
            state["last_failure"] = REDACTOR.redact(f"{type(error).__name__}: {error}")
        self._write_state(environment, "health", state)

    def _call(self, environment: str, action):
        try:
            result = action()
        except _HANDLED as exc:
            self._record_outcome(environment, exc)
            raise
        self._record_outcome(environment, None)
        return result

    # -- sign-in --------------------------------------------------------------------

    def validate_credentials(self, environment: str) -> dict:
        """Ask E*TRADE for a request token: proves the consumer key and signing
        work without touching any account. The token is discarded."""
        def action():
            _, confirmed = self.client(environment).fetch_request_token()
            return {"environment": environment, "consumer_key_accepted": True,
                    "callback_configured": confirmed, "checked_at": iso_utc(self._clock.now())}
        return self._call(environment, action)

    def begin_authorization(self, environment: str) -> str:
        return self._call(environment, lambda: self.client(environment).begin_authorization())

    def complete_authorization(self, environment: str, verifier: str) -> dict:
        return self._call(environment, lambda: self.client(environment).complete_authorization(verifier))

    def renew_authorization(self, environment: str) -> dict:
        return self._call(environment, lambda: self.client(environment).renew())

    def revoke_authorization(self, environment: str) -> None:
        self._call(environment, lambda: self.client(environment).revoke())

    def health(self, environment: str) -> dict:
        self._environment(environment)
        try:
            self._consumer(environment)
            credentials = "present"
        except EtradeError:
            credentials = "missing"
        tokens = TokenStore(self._secrets, self._settings.state_dir, environment)
        _, times = tokens.load_access()
        state = self._read_state(environment, "health")
        return {
            "provider": PROVIDER,
            "environment": environment,
            "credentials": credentials,
            "session": describe_times(times, self._clock.now()),
            "last_success_at": state.get("last_success_at"),
            "last_failure_at": state.get("last_failure_at"),
            "last_failure": state.get("last_failure"),
            "rate_limit": self._limiter.status(RATE_LIMIT),
            "paused": self._control.paused(PROVIDER),
        }

    # -- account snapshot ---------------------------------------------------------------

    def _archive_page(self, archive: RawArchive, job: JobRecord, environment: str, dataset: str,
                      page: Page, report: ValidationReport, subject_ref: str | None) -> None:
        fingerprint = archive.fingerprint(environment, page.endpoint, subject_ref or "",
                                          json.dumps(page.query, sort_keys=True))
        _, added = archive.store(
            job_id=job.id, provider=PROVIDER, environment=environment, dataset=dataset,
            endpoint=f"GET {page.endpoint}", request_fingerprint=fingerprint, payload=page.response.body,
            licence=ACCOUNT_LICENCE, validation_status=report.status, subject_ref=subject_ref,
            sequence=page.sequence)
        job.counters["raw_archived" if added else "raw_already_archived"] += 1

    def run_snapshot(self, environment: str, history_days: int = 729) -> JobRecord:
        """Read every account once, read-only, and archive what was read."""
        self._environment(environment)
        job = self._jobs.create(PROVIDER, environment, "account_snapshot")
        self._jobs.start(job)
        job.counters = {k: 0 for k in ("accounts", "accounts_read", "positions", "orders", "open_orders",
                                       "transactions", "raw_archived", "raw_already_archived")}
        try:
            self._snapshot(job, environment, history_days)
        except _HANDLED as exc:
            self._record_outcome(environment, exc)
            status = "paused" if isinstance(exc, AcquisitionPaused) else "failed"
            self._jobs.finish(job, status, f"{type(exc).__name__}: {exc}")
            return job
        except BaseException as exc:
            self._record_outcome(environment, exc)
            self._jobs.finish(job, "failed", f"{type(exc).__name__}: {exc}")
            raise
        self._record_outcome(environment, None)
        self._jobs.finish(job, "succeeded")
        return job

    def _snapshot(self, job: JobRecord, environment: str, history_days: int) -> None:
        client = self.client(environment)
        archive = self.archive(environment)
        cipher = self._cipher_for_broker_data()
        now = self._clock.now()
        history_state = self._read_state(environment, "history")
        reports: list[ValidationReport] = []

        page = client.list_accounts()
        accounts, report = normalize.accounts(page.payload)
        reports.append(report)
        self._archive_page(archive, job, environment, "accounts", page, report, None)
        job.counters["accounts"] = len(accounts)

        for account in accounts:
            key = account.pop("_account_id_key")
            number = account.pop("_account_id")
            REDACTOR.register(key)
            REDACTOR.register(number)
            ref = "acct_" + cipher.keyed_hash("account", key.encode())[:16]
            account["account_ref"] = ref
            account["account_number_masked"] = mask_identifier(number)
            if str(account.get("status") or "").upper() != "ACTIVE":
                account["skipped"] = "account is not active"
                continue

            page = client.balance(key)
            account["balance"], report = normalize.balance(page.payload)
            reports.append(report)
            self._archive_page(archive, job, environment, "balances", page, report, ref)

            account["positions"] = self._paged(archive, job, environment, "positions", ref,
                                               client.portfolio(key), normalize.positions, reports)

            earliest, end = history_window(now, history_days)
            through = history_state.get(ref, {}).get("history_through")
            start = max(earliest, through - HISTORY_OVERLAP_DAYS * 86400) if through else earliest
            account["history_window"] = {"from": iso_utc(start), "to": iso_utc(end)}
            account["orders"] = self._paged(archive, job, environment, "orders", ref,
                                            client.orders(key, start, end), normalize.orders, reports)
            _check_window(account["orders"], "placed_time", start, end, reports[-1])
            account["transactions"] = self._paged(
                archive, job, environment, "transactions", ref,
                client.transactions(key, start, end), normalize.transactions, reports)
            _check_window(account["transactions"], "transaction_date", start, end, reports[-1])
            history_state[ref] = {"history_through": end}

            job.counters["accounts_read"] += 1
            job.counters["positions"] += len(account["positions"])
            job.counters["orders"] += len(account["orders"])
            job.counters["open_orders"] += sum(1 for o in account["orders"] if o.get("status") == "OPEN")
            job.counters["transactions"] += len(account["transactions"])

        validation = _merge_reports(reports)
        document = {
            "format": SNAPSHOT_FORMAT,
            "normalization_version": normalize.NORMALIZATION_VERSION,
            "provider": PROVIDER,
            "environment": environment,
            "job_id": job.id,
            "retrieved_at": iso_utc(now),
            "licence": ACCOUNT_LICENCE.licence_id,
            "accounts": accounts,
            "validation": validation,
        }
        archive.write_document(f"snapshot-{job.id}", document)
        self._write_state(environment, "history", history_state)
        job.details = {"document": f"snapshot-{job.id}", "validation": validation,
                       "requests": client._http.stats.requests,  # noqa: SLF001 - own client
                       "throttled": client._http.stats.throttled,
                       "retries": client._http.stats.retries}

    def _paged(self, archive: RawArchive, job: JobRecord, environment: str, dataset: str, ref: str,
               pages, normalizer, reports: list[ValidationReport]) -> list[dict]:
        payloads = []
        for page in pages:
            _, page_report = normalizer([page.payload])
            self._archive_page(archive, job, environment, dataset, page, page_report, ref)
            payloads.append(page.payload)
        records, report = normalizer(payloads)
        reports.append(report)
        return records

    def latest_snapshot(self, environment: str) -> dict | None:
        for job in self._jobs.list(limit=200):
            if (job.provider == PROVIDER and job.environment == environment
                    and job.operation == "account_snapshot" and job.status == "succeeded"):
                return self.archive(environment).read_document(job.details["document"])
        return None

    # -- quotes ---------------------------------------------------------------------------

    def quotes(self, environment: str, symbols: list[str]) -> dict:
        def action():
            client = self.client(environment)
            pages = [p.payload for p in client.quotes(symbols)]
            records, messages, report = normalize.quotes(pages)
            return {"environment": environment, "quotes": records, "messages": messages,
                    "validation": report.to_dict(), "archived": QUOTE_LICENCE.permits("retention"),
                    "archive_note": "quotes are not archived: retention under E*TRADE's market data "
                                    "agreement is unknown"}
        return self._call(environment, action)


def _check_window(records: list[dict], field: str, start: float, end: float,
                  report: ValidationReport) -> None:
    """Report records dated outside the history window that was requested: the
    provider ignored the date filter (the sandbox does) or the data is wrong.
    E*TRADE filters by US Eastern calendar date, so one day of slack is allowed."""
    low, high = iso_utc(start - 86400), iso_utc(end + 86400)
    outside = sum(1 for r in records if r.get(field) and not low <= r[field] <= high)
    if outside:
        report.issues.append(f"{outside} {report.dataset} dated outside the requested window "
                             f"{iso_utc(start)[:10]}..{iso_utc(end)[:10]}")


def _merge_reports(reports: list[ValidationReport]) -> list[dict]:
    merged: dict[str, ValidationReport] = {}
    for report in reports:
        target = merged.setdefault(report.dataset, ValidationReport(report.dataset))
        target.records += report.records
        target.issues.extend(report.issues)
        target.fatal = target.fatal or report.fatal
    return [r.to_dict() for r in merged.values()]

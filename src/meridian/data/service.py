"""The data-acquisition application service (MER-ARCH-001).

The command line today, and the REST API, MCP server and web dashboard later,
call these functions and nothing below them. Provider adapters are looked up in
one registry here; no interface imports an adapter.
"""

from __future__ import annotations

import json
import time
from datetime import date

from meridian.data.provider import ProviderAdapter
from meridian.data.providers.bls.adapter import BlsAdapter
from meridian.data.providers.cftc.adapter import CftcAdapter
from meridian.data.providers.etrade.adapter import EtradeAdapter
from meridian.data.providers.openfigi.adapter import OpenFigiAdapter
from meridian.data.providers.sec.adapter import SecAdapter, check_user_agent
from meridian.data.public import PublicContext
from meridian.data.warehouse import PostgresWarehouse, Warehouse
from meridian.platform.clock import Clock, SystemClock, iso_utc
from meridian.platform.config import Settings
from meridian.platform.config import write_private_file
from meridian.platform.control import AcquisitionControl
from meridian.platform.database import (
    SUPERUSER_PASSWORD, Database, DatabaseError, DatabaseSettings, DatabaseUnavailable)
from meridian.platform.dbserver import DatabaseServer
from meridian.platform.http import Transport, UrllibTransport
from meridian.platform.jobs import JobStore
from meridian.platform.ratelimit import RateLimiter
from meridian.platform.secrets import SecretRef, SecretStore, default_secret_store
from meridian.platform.storage import StorageBudget, StorageReport, directory_bytes, free_bytes


class UnknownProvider(LookupError):
    pass


# Provider keys the user can store with `meridian keys set` (desktop keyring, environment "production").
# BLS and OpenFIGI are read today; the others are the names their adapters will read (Stage 2-4, A-3).
PROVIDER_KEYS = {
    "sec": ("user_agent",), "bls": ("api_key",), "openfigi": ("api_key",), "fred": ("api_key",), "bea": ("api_key",),
    "tiingo": ("api_key",), "alpaca": ("key_id", "secret_key"), "alphavantage": ("api_key",),
    "finra": ("client_id", "client_secret"),
}


class UnsupportedOperation(LookupError):
    pass


class AcquisitionService:
    def __init__(self, settings: Settings | None = None, secrets: SecretStore | None = None,
                 transport: Transport | None = None, clock: Clock | None = None,
                 database: Database | None = None, db_server: DatabaseServer | None = None,
                 budget: StorageBudget | None = None, warehouse: Warehouse | None = None) -> None:
        self.settings = settings or Settings.from_env()
        self.clock = clock or SystemClock()
        self.secrets = secrets if secrets is not None else default_secret_store()
        self.database = database or Database(DatabaseSettings.from_env(), self.secrets)
        self.db_server = db_server or DatabaseServer()
        self.budget = budget or StorageBudget.from_env()
        self.control = AcquisitionControl(self.settings.state_dir, self.clock)
        self.limiter = RateLimiter(self.settings.state_dir, self.clock, self.control)
        self.jobs = JobStore(self.settings.jobs_dir, self.clock)
        transport = transport or UrllibTransport()
        self._warehouse = warehouse
        public = self._public_context = PublicContext(self.settings, self.secrets, transport, self.clock, self.limiter, self.control,
                               self.jobs, self.warehouse, lambda: self.storage_report().require_room())
        self._adapters: dict[str, ProviderAdapter] = {
            "etrade": EtradeAdapter(self.settings, self.secrets, transport, self.clock,
                                    self.limiter, self.control, self.jobs),
            "cftc": CftcAdapter(public),
            "bls": BlsAdapter(public),
            "openfigi": OpenFigiAdapter(public),
            "sec": SecAdapter(public),
        }

    def warehouse(self) -> Warehouse:
        """The normalized-data store (PostgreSQL, application role)."""
        return self._warehouse if self._warehouse is not None else PostgresWarehouse(self.database)

    # -- registry ----------------------------------------------------------------

    def _adapter(self, provider: str) -> ProviderAdapter:
        try:
            return self._adapters[provider]
        except KeyError:
            raise UnknownProvider(f"unknown provider {provider!r}; known: {sorted(self._adapters)}") from None

    def _broker(self, provider: str) -> EtradeAdapter:
        adapter = self._adapter(provider)
        if not isinstance(adapter, EtradeAdapter):
            raise UnsupportedOperation(f"{provider} has no account access")
        return adapter

    def list_providers(self) -> list[dict]:
        return [a.describe().to_dict() for a in self._adapters.values()]

    def provider_status(self, provider: str, environment: str) -> dict:
        return self._adapter(provider).health(environment)

    def licence_status(self, provider: str) -> list[dict]:
        return [lic.to_dict() for lic in self._adapter(provider).describe().licences]

    # -- control -------------------------------------------------------------------

    def pause(self, provider: str | None = None, reason: str = "") -> None:
        if provider is not None:
            self._adapter(provider)
        self.control.pause(provider, reason)

    def resume(self, provider: str | None = None) -> None:
        if provider is not None:
            self._adapter(provider)
        self.control.resume(provider)

    def pause_status(self) -> dict:
        return {"global": self.control.paused(None),
                "providers": {p: self.control.paused(p) for p in self._adapters}}

    # -- jobs ------------------------------------------------------------------------

    def list_jobs(self, limit: int = 20) -> list[dict]:
        return [job.to_dict() for job in self.jobs.list(limit)]

    def get_job(self, job_id: str) -> dict:
        return self.jobs.get(job_id).to_dict()

    # -- broker sign-in and account reads (read-only) ------------------------------------

    def validate_credentials(self, provider: str, environment: str) -> dict:
        return self._broker(provider).validate_credentials(environment)

    def begin_authorization(self, provider: str, environment: str) -> str:
        return self._broker(provider).begin_authorization(environment)

    def complete_authorization(self, provider: str, environment: str, verifier: str) -> dict:
        return self._broker(provider).complete_authorization(environment, verifier)

    def renew_authorization(self, provider: str, environment: str) -> dict:
        return self._broker(provider).renew_authorization(environment)

    def revoke_authorization(self, provider: str, environment: str) -> None:
        self._broker(provider).revoke_authorization(environment)

    def run_account_snapshot(self, provider: str, environment: str, history_days: int = 729) -> dict:
        self.storage_report().require_room()
        return self._broker(provider).run_snapshot(environment, history_days).to_dict()

    def latest_account_snapshot(self, provider: str, environment: str) -> dict | None:
        return self._broker(provider).latest_snapshot(environment)

    def get_quotes(self, provider: str, environment: str, symbols: list[str]) -> dict:
        return self._broker(provider).quotes(environment, symbols)

    # -- public sources (Stage 2, ADR-000206) ------------------------------------------------

    def _public(self, provider: str, kind: type):
        adapter = self._adapter(provider)
        if not isinstance(adapter, kind):
            raise UnsupportedOperation(f"{provider} does not offer this operation")
        return adapter

    def cot_pull(self, report_type: str = "legacy", variant: str = "futures_only", since: date | None = None,
                 weeks: int = 52) -> dict:
        return self._public("cftc", CftcAdapter).pull(report_type, variant, since, weeks).to_dict()

    def cot_markets(self, report_type: str = "legacy", variant: str = "futures_only",
                    search: str | None = None) -> list[dict]:
        return self._public("cftc", CftcAdapter).markets(report_type, variant, search)

    def cot_history(self, code: str, report_type: str = "legacy", variant: str = "futures_only",
                    limit: int = 12) -> list[dict]:
        return self._public("cftc", CftcAdapter).history(report_type, variant, code, limit)

    def bls_pull(self, series_ids: list[str] | None = None, start_year: int | None = None,
                 end_year: int | None = None) -> dict:
        return self._public("bls", BlsAdapter).pull(series_ids, start_year, end_year).to_dict()

    def bls_series(self, series_id: str, limit: int = 24) -> dict | None:
        return self._public("bls", BlsAdapter).series(series_id, limit)

    def figi_map(self, tickers: list[str], exch_code: str = "US") -> dict:
        return self._public("openfigi", OpenFigiAdapter).map(tickers, exch_code).to_dict()

    def figi_show(self, ticker: str, exch_code: str = "US") -> list[dict]:
        return self._public("openfigi", OpenFigiAdapter).show(ticker, exch_code)

    def sec_pull(self, identifiers: list[str], facts: bool = True, all_pages: bool | None = None) -> dict:
        return self._public("sec", SecAdapter).pull(identifiers, facts, all_pages).to_dict()

    def sec_filings(self, identifier: str, form: str | None = None, limit: int = 20) -> tuple[dict | None, list]:
        return self._public("sec", SecAdapter).filings(identifier, form, limit)

    def sec_facts(self, identifier: str, tag: str, taxonomy: str = "us-gaap", unit: str = "USD",
                  as_of: str | None = None, limit: int = 20) -> tuple[dict | None, list]:
        return self._public("sec", SecAdapter).facts(identifier, tag, taxonomy, unit, as_of, limit)

    def data_summary(self) -> dict:
        return self.warehouse().summary()

    def key_status(self) -> list[dict]:
        """Which provider keys are stored (never their values)."""
        return [{"provider": provider, "item": item,
                 "stored": bool(self.secrets.get(SecretRef(provider, "production", item)))}
                for provider, items in PROVIDER_KEYS.items() for item in items]

    def set_key(self, provider: str, item: str, value: str) -> dict:
        """Store a provider key in the secret store; the value is never returned."""
        if item not in PROVIDER_KEYS.get(provider, ()):
            raise UnsupportedOperation(f"unknown key {provider}/{item}; known: "
                                       + ", ".join(f"{p}/{i}" for p, items in PROVIDER_KEYS.items() for i in items))
        value = value.strip()
        if (provider, item) == ("sec", "user_agent"):  # not a secret but personal data: kept out of files
            check_user_agent(value)
        elif not value or any(c.isspace() for c in value) or len(value) > 512:
            raise ValueError("the key is empty, contains spaces or is too long")
        self.secrets.set(SecretRef(provider, "production", item), value)
        return {"provider": provider, "item": item, "stored": True}

    def terms_status(self) -> list[dict]:
        """Providers whose terms bind by use, and whether the user accepted them."""
        accepted = self._public_context.acceptances()
        return [{"provider": provider, "licence_id": licence.licence_id, "terms_url": licence.terms_url,
                 "accepted": accepted.get(licence.licence_id)}
                for provider, adapter in self._adapters.items()
                for licence in getattr(adapter, "binding_terms", ())]

    def accept_terms(self, provider: str) -> list[dict]:
        """Record that the user accepts a provider's binding terms. Only the user
        runs this (the `meridian terms accept` command)."""
        licences = getattr(self._adapter(provider), "binding_terms", ())
        if not licences:
            raise UnsupportedOperation(f"{provider} has no terms that bind by use to accept")
        return [self._public_context.accept_terms(licence) for licence in licences]

    # -- storage -------------------------------------------------------------------------

    def storage_report(self) -> StorageReport:
        """Meridian's disk use against its budget and the free-space floor
        (ADR-000205). Acquisitions call ``require_room`` on it before they start."""
        notes: list[str] = []
        parts = {
            "broker": directory_bytes(self.settings.broker_dir),
            "archive": directory_bytes(self.settings.archive_dir),
            "state": directory_bytes(self.settings.state_dir),
            "jobs": directory_bytes(self.settings.jobs_dir),
            "database": self._database_bytes(notes),
        }
        return StorageReport(parts, free_bytes(self.settings.data_dir), self.budget, notes)

    def storage_usage(self) -> dict:
        return {"data_dir": str(self.settings.data_dir), **self.storage_report().to_dict()}

    def _database_bytes(self, notes: list[str]) -> int:
        """The database's size, measured when it is reachable and remembered for
        when it is not."""
        cache = self.settings.state_dir / "database-size.json"
        try:
            size = self.database.size_bytes()
        except (DatabaseUnavailable, DatabaseError):
            try:
                last = json.loads(cache.read_text())
            except (FileNotFoundError, ValueError):
                notes.append("database size unknown: not reachable and never measured")
                return 0
            notes.append(f"database not reachable; size last measured {last['measured_at']}")
            return int(last["bytes"])
        write_private_file(cache, json.dumps(
            {"bytes": size, "measured_at": iso_utc(self.clock.now())}).encode())
        return size

    # -- database (D-01, ADR-000205) ------------------------------------------------------

    def database_up(self, wait_seconds: int = 120) -> dict:
        """Start PostgreSQL (creating passwords, roles and the database on first
        use) and bring the schema up to date."""
        self.database.ensure_passwords()
        server = self.db_server.up(self.database.password(SUPERUSER_PASSWORD), self.database.settings.port)
        deadline = time.monotonic() + wait_seconds
        while True:  # the container reports healthy slightly before it accepts TCP logins
            try:
                actions = self.database.bootstrap()
                break
            except DatabaseUnavailable:
                if time.monotonic() > deadline:
                    raise
                time.sleep(1)
        migrated = self.database.migrate()
        return {"server": server, "set_up": actions, "migrated": migrated,
                "database": self.database.status()}

    def database_status(self) -> dict:
        return {"server": self.db_server.state(), "database": self.database.status()}

    def database_migrate(self) -> dict:
        return self.database.migrate()

    def database_stop(self) -> dict:
        return {"server": self.db_server.stop()}

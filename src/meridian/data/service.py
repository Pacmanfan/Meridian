"""The data-acquisition application service (MER-ARCH-001).

The command line today, and the REST API, MCP server and web dashboard later,
call these functions and nothing below them. Provider adapters are looked up in
one registry here; no interface imports an adapter.
"""

from __future__ import annotations

from meridian.data.provider import ProviderAdapter
from meridian.data.providers.etrade.adapter import EtradeAdapter
from meridian.platform.clock import Clock, SystemClock
from meridian.platform.config import Settings
from meridian.platform.control import AcquisitionControl
from meridian.platform.http import Transport, UrllibTransport
from meridian.platform.jobs import JobStore
from meridian.platform.ratelimit import RateLimiter
from meridian.platform.secrets import SecretStore, default_secret_store


class UnknownProvider(LookupError):
    pass


class UnsupportedOperation(LookupError):
    pass


class AcquisitionService:
    def __init__(self, settings: Settings | None = None, secrets: SecretStore | None = None,
                 transport: Transport | None = None, clock: Clock | None = None) -> None:
        self.settings = settings or Settings.from_env()
        self.clock = clock or SystemClock()
        self.secrets = secrets if secrets is not None else default_secret_store()
        self.control = AcquisitionControl(self.settings.state_dir, self.clock)
        self.limiter = RateLimiter(self.settings.state_dir, self.clock, self.control)
        self.jobs = JobStore(self.settings.jobs_dir, self.clock)
        transport = transport or UrllibTransport()
        self._adapters: dict[str, ProviderAdapter] = {
            "etrade": EtradeAdapter(self.settings, self.secrets, transport, self.clock,
                                    self.limiter, self.control, self.jobs),
        }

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
        return self._broker(provider).run_snapshot(environment, history_days).to_dict()

    def latest_account_snapshot(self, provider: str, environment: str) -> dict | None:
        return self._broker(provider).latest_snapshot(environment)

    def get_quotes(self, provider: str, environment: str, symbols: list[str]) -> dict:
        return self._broker(provider).quotes(environment, symbols)

    # -- storage -------------------------------------------------------------------------

    def storage_usage(self) -> dict:
        def size(path) -> int:
            if not path.exists():
                return 0
            return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())
        return {"data_dir": str(self.settings.data_dir),
                "broker_bytes": size(self.settings.broker_dir),
                "archive_bytes": size(self.settings.archive_dir),
                "state_bytes": size(self.settings.state_dir),
                "jobs_bytes": size(self.settings.jobs_dir)}

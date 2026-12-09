"""What the public-source adapters share (Stage 2, ADR-000206): their runtime
context and the job frame around an acquisition.

A public source has one environment, ``production``. Its raw answers are kept
compressed in ``archive/<provider>/production/`` (not encrypted: public data),
its normalized rows go to the :mod:`meridian.data.warehouse`. Nothing here is
specific to one vendor.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Callable

from meridian.data.archive import RawArchive
from meridian.data.licensing import LicenceTerms, LicenceViolation
from meridian.data.provider import ValidationReport
from meridian.data.warehouse import Warehouse
from meridian.platform.clock import Clock, iso_utc
from meridian.platform.config import Settings, write_private_file
from meridian.platform.control import AcquisitionControl, AcquisitionPaused
from meridian.platform.database import DatabaseError, DatabaseUnavailable
from meridian.platform.http import HttpResponse, RetriesExhausted, Transport
from meridian.platform.jobs import JobRecord, JobStore
from meridian.platform.ratelimit import RateLimiter, RateLimitPolicy
from meridian.platform.redaction import REDACTOR
from meridian.platform.secrets import SecretStore, SecretStoreError
from meridian.platform.storage import StorageExhausted

ENVIRONMENT = "production"
USER_AGENT = "Meridian/0.1 (personal research software; read-only)"


class SourceError(RuntimeError):
    """A provider answered, but not with what was asked for."""


class TermsNotAccepted(SourceError):
    """The provider's terms say that using the service is accepting them, and
    the user has not recorded that they accept them."""


HANDLED = (SourceError, RetriesExhausted, LicenceViolation, SecretStoreError, AcquisitionPaused,
           DatabaseUnavailable, DatabaseError, StorageExhausted)


@dataclass
class PublicContext:
    settings: Settings
    secrets: SecretStore
    transport: Transport
    clock: Clock
    limiter: RateLimiter
    control: AcquisitionControl
    jobs: JobStore
    warehouse: Callable[[], Warehouse]
    require_room: Callable[[], None]

    def archive(self, provider: str) -> RawArchive:
        return RawArchive(self.settings.archive_dir / provider / ENVIRONMENT, self.clock, compress=True)

    def now_iso(self) -> str:
        return iso_utc(self.clock.now())

    # Terms that bind by use (MER-ACQ-019). Only the user records an acceptance,
    # with `meridian terms accept <provider>`; nothing in Meridian does it for them.

    def _acceptance_file(self):
        return self.settings.state_dir / "terms-accepted.json"

    def acceptances(self) -> dict:
        path = self._acceptance_file()
        return json.loads(path.read_text()) if path.exists() else {}

    def accept_terms(self, licence: LicenceTerms) -> dict:
        records = self.acceptances()
        records[licence.licence_id] = {"provider": licence.provider, "terms_url": licence.terms_url,
                                       "accepted_at": self.now_iso(), "how": "meridian terms accept"}
        write_private_file(self._acceptance_file(), json.dumps(records, indent=2, sort_keys=True).encode())
        return records[licence.licence_id]

    def require_acceptance(self, licences: tuple[LicenceTerms, ...]) -> None:
        records = self.acceptances()
        for licence in licences:
            if licence.licence_id not in records:
                raise TermsNotAccepted(
                    f"{licence.provider}: its terms ({licence.terms_url}) say that using the service is "
                    f"accepting them; read them, then run `meridian terms accept {licence.provider}`")


def run_job(ctx: PublicContext, provider: str, operation: str,
            body: Callable[[JobRecord, RawArchive, Warehouse], None],
            binding_terms: tuple[LicenceTerms, ...] = ()) -> JobRecord:
    """Run ``body`` as one acquisition job: terms that bind by use and storage
    checked first, status and a redacted error recorded, failures reported in the
    job rather than raised (except interruptions, which are recorded and re-raised)."""
    job = ctx.jobs.create(provider, ENVIRONMENT, operation)
    ctx.jobs.start(job)
    try:
        ctx.require_acceptance(binding_terms)
        ctx.require_room()
        body(job, ctx.archive(provider), ctx.warehouse())
    except HANDLED as exc:
        status = "paused" if isinstance(exc, AcquisitionPaused) else "failed"
        ctx.jobs.finish(job, status, REDACTOR.redact(f"{type(exc).__name__}: {exc}"))
        return job
    except BaseException as exc:
        ctx.jobs.finish(job, "failed", REDACTOR.redact(f"{type(exc).__name__}: {exc}"))
        raise
    ctx.jobs.finish(job, "succeeded")
    return job


def describe_rate_limit(policy: RateLimitPolicy) -> dict:
    """A policy as ProviderDescription.rate_limit, the same shape for every provider."""
    return {"scope": policy.scope, "basis": policy.basis, "min_interval_seconds": policy.min_interval,
            "max_concurrent": policy.max_concurrent,
            "windows": [{"limit": c, "seconds": s} for c, s in policy.windows]}


def archive_response(archive: RawArchive, job: JobRecord, provider: str, dataset: str, endpoint: str,
                     request_key: str, response: HttpResponse, licence: LicenceTerms,
                     report: ValidationReport, sequence: int = 0) -> str:
    """Keep the raw answer; returns its content address."""
    entry, added = archive.store(
        job_id=job.id, provider=provider, environment=ENVIRONMENT, dataset=dataset, endpoint=endpoint,
        request_fingerprint=archive.fingerprint(endpoint, request_key), payload=response.body,
        licence=licence, validation_status=report.status, sequence=sequence)
    job.counters["raw_archived" if added else "raw_already_archived"] = (
        job.counters.get("raw_archived" if added else "raw_already_archived", 0) + 1)
    return entry.address


def decode_json(response: HttpResponse, what: str) -> object:
    if response.status != 200:
        snippet = response.body[:200].decode("utf-8", "replace").strip().replace("\n", " ")
        raise SourceError(f"{what}: HTTP {response.status}: {snippet}")
    try:
        return response.json()
    except ValueError:
        raise SourceError(f"{what}: answer is not JSON "
                          f"({response.headers.get('content-type', 'no content type')})") from None

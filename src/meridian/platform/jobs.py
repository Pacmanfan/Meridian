"""Acquisition job records (MER-ACQ-007, MER-ARCH-006).

Every acquisition run is a job with an opaque identifier, a status, timestamps,
counters and a redacted error. Until the PostgreSQL job queue of the Phase 0.5
architecture exists (docs/architecture/12-data-acquisition.md), each job is one
JSON file written atomically under the data directory. A job left ``running``
by a process that no longer exists reads as ``interrupted``; running the same
acquisition again resumes it, because archiving is idempotent.
"""

from __future__ import annotations

import json
import os
import re
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

from meridian.platform.clock import Clock, iso_utc
from meridian.platform.config import ensure_private_dir, write_private_file
from meridian.platform.redaction import REDACTOR

STATUSES = ("queued", "running", "succeeded", "failed", "paused", "cancelled", "interrupted")
_JOB_ID = re.compile(r"acq_[0-9a-f]{32}")


@dataclass
class JobRecord:
    id: str
    provider: str
    environment: str
    operation: str
    status: str
    created_at: str
    started_at: str | None = None
    finished_at: str | None = None
    pid: int | None = None
    counters: dict = field(default_factory=dict)
    details: dict = field(default_factory=dict)
    error: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


class JobNotFound(LookupError):
    pass


class JobStore:
    def __init__(self, jobs_dir: Path, clock: Clock) -> None:
        self._dir = jobs_dir
        self._clock = clock

    def _path(self, job_id: str) -> Path:
        if not _JOB_ID.fullmatch(job_id):
            raise JobNotFound(job_id)
        return self._dir / f"{job_id}.json"

    def save(self, job: JobRecord) -> None:
        ensure_private_dir(self._dir)
        write_private_file(self._path(job.id), json.dumps(job.to_dict(), indent=1).encode())

    def create(self, provider: str, environment: str, operation: str) -> JobRecord:
        job = JobRecord(id="acq_" + uuid.uuid4().hex, provider=provider, environment=environment,
                        operation=operation, status="queued", created_at=iso_utc(self._clock.now()))
        self.save(job)
        return job

    def start(self, job: JobRecord) -> None:
        job.status = "running"
        job.started_at = iso_utc(self._clock.now())
        job.pid = os.getpid()
        self.save(job)

    def finish(self, job: JobRecord, status: str, error: str | None = None) -> None:
        if status not in STATUSES:
            raise ValueError(status)
        job.status = status
        job.finished_at = iso_utc(self._clock.now())
        job.error = REDACTOR.redact(error) if error else None
        self.save(job)

    def get(self, job_id: str) -> JobRecord:
        try:
            data = json.loads(self._path(job_id).read_text())
        except FileNotFoundError:
            raise JobNotFound(job_id) from None
        job = JobRecord(**data)
        if job.status == "running" and job.pid and not _alive(job.pid):
            job.status = "interrupted"
        return job

    def list(self, limit: int = 20) -> list[JobRecord]:
        if not self._dir.exists():
            return []
        paths = sorted(self._dir.glob("acq_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        return [self.get(p.stem) for p in paths[:limit]]


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True

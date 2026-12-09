"""Global and per-provider pause of data acquisition (MER-ACQ-004).

A pause is a flag file under the state directory, so it reaches every process.
The rate limiter checks it before granting each request: a paused acquisition
stops between requests, never in the middle of writing a record.
"""

from __future__ import annotations

import json
from pathlib import Path

from meridian.platform.clock import Clock, iso_utc
from meridian.platform.config import ensure_private_dir, write_private_file


class AcquisitionPaused(RuntimeError):
    pass


class AcquisitionControl:
    def __init__(self, state_dir: Path, clock: Clock) -> None:
        self._dir = state_dir / "control"
        self._clock = clock

    def _flag(self, provider: str | None) -> Path:
        return self._dir / ("paused-global.json" if provider is None else f"paused-{provider}.json")

    def pause(self, provider: str | None = None, reason: str = "") -> None:
        ensure_private_dir(self._dir)
        body = {"since": iso_utc(self._clock.now()), "reason": reason}
        write_private_file(self._flag(provider), json.dumps(body).encode())

    def resume(self, provider: str | None = None) -> None:
        self._flag(provider).unlink(missing_ok=True)

    def paused(self, provider: str | None = None) -> dict | None:
        """The pause that applies to ``provider`` (global first), or None."""
        for scope in (None, provider) if provider else (None,):
            flag = self._flag(scope)
            if flag.exists():
                try:
                    body = json.loads(flag.read_text())
                except (OSError, ValueError):
                    body = {}
                body["scope"] = "global" if scope is None else scope
                return body
        return None

    def check(self, provider: str) -> None:
        state = self.paused(provider)
        if state:
            raise AcquisitionPaused(f"acquisition is paused ({state['scope']})")

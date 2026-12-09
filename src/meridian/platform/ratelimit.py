"""The shared rate-limit manager (MER-ACQ-002, MER-ACQ-003).

Every request to a provider first takes a lease from the limiter. The ledger of
each quota scope is a small JSON file under the state directory, read and
written under an exclusive file lock, so every process and thread on the
machine draws on the same budget: two jobs never each spend a provider's whole
quota.

A policy combines a minimum spacing between request starts, request windows
(per minute, hour, day ...), and a concurrency limit. Starting values follow
the acquisition specification: at most half of a published limit, or one
request every two seconds with one request in flight when nothing is published.

A throttling answer (HTTP 429) blocks the whole scope for the time the provider
asked for (or ``default_block``) and doubles the spacing; the spacing returns
step by step to its configured value after a run of successful requests.
"""

from __future__ import annotations

import fcntl
import json
import math
import os
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from meridian.platform.clock import Clock
from meridian.platform.config import ensure_private_dir, write_private_file
from meridian.platform.control import AcquisitionControl

_WINDOW_SECONDS = {"second": 1.0, "minute": 60.0, "hour": 3600.0, "day": 86400.0}


@dataclass(frozen=True)
class RateLimitPolicy:
    scope: str
    min_interval: float
    max_concurrent: int = 1
    windows: tuple[tuple[int, float], ...] = ()
    default_block: float = 60.0
    max_penalty: float = 16.0
    recovery_successes: int = 20
    lease_seconds: float = 300.0
    basis: str = ""

    @classmethod
    def unpublished(cls, scope: str, daily_budget: int | None = None) -> "RateLimitPolicy":
        """Default for a provider that publishes no limit: one request every two
        seconds, one in flight, plus an optional conservative daily budget."""
        windows = ((daily_budget, 86400.0),) if daily_budget else ()
        return cls(scope=scope, min_interval=2.0, max_concurrent=1, windows=windows,
                   basis="no published limit: 1 request / 2 s, 1 concurrent")

    @classmethod
    def from_published(cls, scope: str, limits: dict[str, int], max_concurrent: int = 1,
                       fraction: float = 0.5) -> "RateLimitPolicy":
        """Policy at ``fraction`` (at most one half) of published ``limits``,
        given as {"second"|"minute"|"hour"|"day": count}."""
        if not 0 < fraction <= 0.5:
            raise ValueError("a published limit is used at no more than half its value")
        windows = []
        for unit, count in sorted(limits.items(), key=lambda item: _WINDOW_SECONDS[item[0]]):
            windows.append((max(1, math.floor(count * fraction)), _WINDOW_SECONDS[unit]))
        # The shortest window sets the spacing; longer windows are budgets.
        min_interval = windows[0][1] / windows[0][0] if windows else 2.0
        return cls(scope=scope, min_interval=min_interval, max_concurrent=max_concurrent,
                   windows=tuple(windows),
                   basis=f"{int(fraction * 100)}% of published limits {limits}")


@dataclass(frozen=True)
class Lease:
    scope: str
    lease_id: str
    granted_at: float


class RateLimiter:
    def __init__(self, state_dir: Path, clock: Clock, control: AcquisitionControl | None = None,
                 poll_seconds: float = 0.25) -> None:
        self._dir = state_dir / "ratelimit"
        self._clock = clock
        self._control = control
        self._poll = poll_seconds

    # -- ledger -------------------------------------------------------------

    @contextmanager
    def _ledger(self, scope: str) -> Iterator[dict]:
        ensure_private_dir(self._dir)
        lock_path = self._dir / f"{scope}.lock"
        fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            path = self._dir / f"{scope}.json"
            try:
                state = json.loads(path.read_text())
            except (FileNotFoundError, ValueError):
                state = {}
            state.setdefault("history", [])
            state.setdefault("in_flight", {})
            state.setdefault("blocked_until", 0.0)
            state.setdefault("penalty", 1.0)
            state.setdefault("successes", 0)
            state.setdefault("throttle_events", 0)
            before = json.dumps(state, sort_keys=True)
            yield state
            if json.dumps(state, sort_keys=True) != before:
                write_private_file(path, json.dumps(state).encode())
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    @staticmethod
    def _alive(pid: int) -> bool:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True

    def _prune(self, state: dict, policy: RateLimitPolicy, now: float) -> None:
        horizon = max([w for _, w in policy.windows] + [policy.min_interval * policy.max_penalty])
        state["history"] = [t for t in state["history"] if now - t < horizon]
        state["in_flight"] = {
            k: v for k, v in state["in_flight"].items()
            if v["expires"] > now and self._alive(v["pid"])
        }

    def _wait_seconds(self, state: dict, policy: RateLimitPolicy, now: float) -> float:
        waits = [state["blocked_until"] - now]
        if state["history"]:
            last = max(state["history"])
            waits.append(last + policy.min_interval * state["penalty"] - now)
        for count, seconds in policy.windows:
            recent = sorted(t for t in state["history"] if now - t < seconds)
            if len(recent) >= count:
                waits.append(recent[len(recent) - count] + seconds - now)
        if len(state["in_flight"]) >= policy.max_concurrent:
            waits.append(self._poll)
        return max(waits)

    # -- public -------------------------------------------------------------

    def acquire(self, policy: RateLimitPolicy, provider: str) -> Lease:
        """Block until a request may start, then return its lease.

        Raises :class:`AcquisitionPaused` (without waiting) when acquisition is
        paused for ``provider``.
        """
        while True:
            if self._control is not None:
                self._control.check(provider)
            now = self._clock.now()
            with self._ledger(policy.scope) as state:
                self._prune(state, policy, now)
                wait = self._wait_seconds(state, policy, now)
                if wait <= 0:
                    lease = Lease(policy.scope, uuid.uuid4().hex, now)
                    state["history"].append(now)
                    state["in_flight"][lease.lease_id] = {
                        "pid": os.getpid(), "expires": now + policy.lease_seconds}
                    return lease
            # Sleep in short steps so a pause takes effect promptly.
            self._clock.sleep(min(wait, 5.0))

    def release(self, policy: RateLimitPolicy, lease: Lease, outcome: str,
                retry_after: float | None = None) -> None:
        """Return a lease. ``outcome`` is ``ok``, ``error`` or ``throttled``."""
        now = self._clock.now()
        with self._ledger(policy.scope) as state:
            state["in_flight"].pop(lease.lease_id, None)
            if outcome == "throttled":
                block = retry_after if retry_after is not None else policy.default_block
                state["blocked_until"] = max(state["blocked_until"], now + block)
                state["penalty"] = min(state["penalty"] * 2.0, policy.max_penalty)
                state["successes"] = 0
                state["throttle_events"] += 1
                state["last_throttled_at"] = now
            elif outcome == "ok":
                state["successes"] += 1
                if state["penalty"] > 1.0 and state["successes"] >= policy.recovery_successes:
                    state["penalty"] = max(1.0, state["penalty"] / 2.0)
                    state["successes"] = 0

    def status(self, policy: RateLimitPolicy) -> dict:
        now = self._clock.now()
        with self._ledger(policy.scope) as state:
            self._prune(state, policy, now)
            return {
                "scope": policy.scope,
                "basis": policy.basis,
                "min_interval_seconds": policy.min_interval,
                "effective_interval_seconds": policy.min_interval * state["penalty"],
                "max_concurrent": policy.max_concurrent,
                "in_flight": len(state["in_flight"]),
                "blocked_for_seconds": max(0.0, state["blocked_until"] - now),
                "throttle_events": state["throttle_events"],
                "windows": [
                    {"limit": count, "seconds": seconds,
                     "used": sum(1 for t in state["history"] if now - t < seconds)}
                    for count, seconds in policy.windows
                ],
            }

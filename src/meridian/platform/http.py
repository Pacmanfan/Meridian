"""HTTP with rate limiting, retries and redaction (MER-ACQ-002, MER-ACQ-003).

:class:`HttpClient` takes a lease from the shared rate limiter for every
attempt, retries transient failures (HTTP 429, 500, 502, 503, 504, timeouts,
network errors) with exponential backoff and jitter, honours ``Retry-After``,
and reports a throttling answer to the limiter so the whole quota scope waits.
Error messages carry a redaction-safe description of the request, never its
URL, headers or credentials.
"""

from __future__ import annotations

import email.utils
import gzip
import json
import random
import socket
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Callable, Protocol

from meridian.platform.clock import Clock
from meridian.platform.ratelimit import RateLimitPolicy, RateLimiter
from meridian.platform.redaction import REDACTOR


@dataclass
class HttpRequest:
    method: str
    url: str
    headers: dict[str, str] = field(default_factory=dict)
    body: bytes | None = None


@dataclass
class HttpResponse:
    status: int
    headers: dict[str, str]
    body: bytes

    def json(self) -> object:
        """Parse the body; numbers become :class:`Decimal` to keep exact values."""
        return json.loads(self.body.decode("utf-8"), parse_float=Decimal)


class TransportError(RuntimeError):
    """A transient network failure: timeout, refused connection, DNS error."""


class Transport(Protocol):
    def send(self, request: HttpRequest, timeout: float) -> HttpResponse: ...


def decode_content(headers: dict[str, str], body: bytes) -> tuple[dict[str, str], bytes]:
    """Undo a gzip ``Content-Encoding`` (asked for with ``Accept-Encoding: gzip``),
    so callers and the raw archive see the provider's document itself."""
    if headers.get("content-encoding", "").strip().lower() == "gzip" and body:
        try:
            body = gzip.decompress(body)
        except (OSError, EOFError):
            raise TransportError("network failure: corrupt gzip body") from None
        headers = {k: v for k, v in headers.items() if k not in ("content-encoding", "content-length")}
    return headers, body


class UrllibTransport:
    def send(self, request: HttpRequest, timeout: float) -> HttpResponse:
        req = urllib.request.Request(request.url, data=request.body, method=request.method,
                                     headers=request.headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                headers, body = decode_content({k.lower(): v for k, v in resp.headers.items()}, resp.read())
                return HttpResponse(resp.status, headers, body)
        except urllib.error.HTTPError as exc:
            body = exc.read() if exc.fp is not None else b""
            headers, body = decode_content({k.lower(): v for k, v in (exc.headers or {}).items()}, body)
            return HttpResponse(exc.code, headers, body)
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError) as exc:
            reason = getattr(exc, "reason", exc)
            raise TransportError(f"network failure: {type(reason).__name__}") from None


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 5
    base_delay: float = 1.0
    max_delay: float = 60.0
    max_retry_after: float = 900.0
    retry_statuses: tuple[int, ...] = (429, 500, 502, 503, 504)
    # A provider adapter may name further answers that are transient for it.
    transient: Callable[[HttpResponse], bool] | None = None

    def is_transient(self, response: HttpResponse) -> bool:
        return response.status in self.retry_statuses or bool(self.transient and self.transient(response))

    def backoff(self, attempt: int, rng: random.Random) -> float:
        """Exponential backoff with jitter: between half and all of
        ``base * 2**(attempt-1)``, capped at ``max_delay``."""
        ceiling = min(self.max_delay, self.base_delay * (2 ** (attempt - 1)))
        return ceiling / 2 + rng.uniform(0, ceiling / 2)


def parse_retry_after(value: str | None, now: float) -> float | None:
    """Seconds to wait from a ``Retry-After`` header (delta-seconds or HTTP-date)."""
    if not value:
        return None
    value = value.strip()
    if value.isdigit():
        return float(value)
    try:
        when = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if when is None:
        return None
    return max(0.0, when.timestamp() - now)


class RetriesExhausted(RuntimeError):
    def __init__(self, description: str, attempts: int, last: str) -> None:
        super().__init__(f"{description}: gave up after {attempts} attempts ({last})")
        self.attempts = attempts
        self.last = last


@dataclass
class HttpStats:
    requests: int = 0
    throttled: int = 0
    retries: int = 0


class HttpClient:
    def __init__(self, transport: Transport, limiter: RateLimiter, policy: RateLimitPolicy,
                 provider: str, clock: Clock, retry: RetryPolicy | None = None,
                 rng: random.Random | None = None, timeout: float = 30.0) -> None:
        self._transport = transport
        self._limiter = limiter
        self._policy = policy
        self._provider = provider
        self._clock = clock
        self._retry = retry or RetryPolicy()
        self._rng = rng or random.Random()
        self._timeout = timeout
        self.stats = HttpStats()

    @property
    def policy(self) -> RateLimitPolicy:
        return self._policy

    def send(self, build: Callable[[], HttpRequest], description: str) -> HttpResponse:
        """Send the request ``build()`` returns, retrying transient failures.

        ``build`` is called once per attempt so that signed requests get a fresh
        nonce and timestamp. ``description`` names the request in errors and
        must not contain identifiers (e.g. ``GET /v1/accounts/{accountIdKey}/balance``).
        """
        last = "no attempt"
        for attempt in range(1, self._retry.max_attempts + 1):
            lease = self._limiter.acquire(self._policy, self._provider)
            self.stats.requests += 1
            try:
                response = self._transport.send(build(), self._timeout)
            except TransportError as exc:
                self._limiter.release(self._policy, lease, "error")
                last = REDACTOR.redact(exc)
                if attempt < self._retry.max_attempts:
                    self.stats.retries += 1
                    self._clock.sleep(self._retry.backoff(attempt, self._rng))
                continue
            if not self._retry.is_transient(response):
                self._limiter.release(self._policy, lease, "ok" if response.status < 400 else "error")
                return response
            retry_after = parse_retry_after(response.headers.get("retry-after"), self._clock.now())
            if retry_after is not None:
                retry_after = min(retry_after, self._retry.max_retry_after)
            last = f"HTTP {response.status}"
            if response.status == 429:
                # The limiter blocks the whole scope; the next acquire waits it out.
                self.stats.throttled += 1
                self._limiter.release(self._policy, lease, "throttled", retry_after)
            else:
                self._limiter.release(self._policy, lease, "error")
                if attempt < self._retry.max_attempts:
                    delay = retry_after if retry_after is not None else self._retry.backoff(attempt, self._rng)
                    self._clock.sleep(delay)
            if attempt < self._retry.max_attempts:
                self.stats.retries += 1
        raise RetriesExhausted(description, self._retry.max_attempts, last)

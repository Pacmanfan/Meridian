"""The E*TRADE token lifecycle (MER-ACQ-011).

Documented rules (https://apisb.etrade.com/docs/api/authorization/):

* A request token "is only valid for 5 minutes".
* The user signs in on E*TRADE's authorize page and receives a verifier code;
  the request token and verifier are exchanged for an access token.
* "By default, the access token expires at the end of the current calendar
  day, US Eastern time." After that "no requests will be processed for that
  token until the OAuth process is repeated" (the user signs in again).
* "If the application does not make any requests for two hours, the access
  token is inactivated"; Renew Access Token reactivates it, but never past
  midnight Eastern.

The token and its secret are kept in the secret store (desktop keyring). The
times of issue and last use are not secret and are kept in the state
directory, so every process sees the same idle clock without writing to the
keyring on each request.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from enum import Enum
from pathlib import Path
from zoneinfo import ZoneInfo

from meridian.platform.clock import iso_utc
from meridian.platform.config import ensure_private_dir, write_private_file
from meridian.platform.secrets import SecretRef, SecretStore

EASTERN = ZoneInfo("America/New_York")
REQUEST_TOKEN_TTL = 5 * 60.0
IDLE_LIMIT = 2 * 3600.0
# Renew a little before E*TRADE's two-hour mark rather than exactly on it.
IDLE_MARGIN = 5 * 60.0

PROVIDER = "etrade"


class TokenStatus(str, Enum):
    ABSENT = "absent"          # never authorized, or signed out
    ACTIVE = "active"          # usable now
    IDLE = "idle"              # inactive for two hours: renew before use
    EXPIRED = "expired"        # past midnight US Eastern: the user must sign in again
    INVALID = "invalid"        # rejected by E*TRADE (revoked): the user must sign in again


def eastern_day_end(epoch_seconds: float) -> float:
    """The next midnight in US Eastern time after ``epoch_seconds``, as epoch seconds."""
    local = datetime.fromtimestamp(epoch_seconds, tz=EASTERN)
    midnight = datetime.combine(local.date() + timedelta(days=1), time(0, 0), tzinfo=EASTERN)
    return midnight.timestamp()


@dataclass
class SessionTimes:
    issued_at: float
    last_used_at: float
    invalid: bool = False

    def expires_at(self) -> float:
        return eastern_day_end(self.issued_at)

    def status(self, now: float) -> TokenStatus:
        if self.invalid:
            return TokenStatus.INVALID
        if now >= self.expires_at():
            return TokenStatus.EXPIRED
        if now - self.last_used_at >= IDLE_LIMIT - IDLE_MARGIN:
            return TokenStatus.IDLE
        return TokenStatus.ACTIVE


@dataclass(frozen=True)
class TokenPair:
    token: str
    secret: str

    def __repr__(self) -> str:
        return "TokenPair(<redacted>)"


class TokenStore:
    def __init__(self, secrets: SecretStore, state_dir: Path, environment: str) -> None:
        self._secrets = secrets
        self._environment = environment
        self._times_path = state_dir / "providers" / f"{PROVIDER}-{environment}-session.json"

    def _ref(self, item: str) -> SecretRef:
        return SecretRef(PROVIDER, self._environment, item)

    # access token ----------------------------------------------------------

    def load_access(self) -> tuple[TokenPair | None, SessionTimes | None]:
        raw = self._secrets.get(self._ref("access_token"))
        if not raw:
            return None, None
        data = json.loads(raw)
        pair = TokenPair(data["token"], data["secret"])
        try:
            times = SessionTimes(**json.loads(self._times_path.read_text()))
        except (FileNotFoundError, ValueError, TypeError):
            # Times lost: assume the token is as old as possible within its day.
            times = SessionTimes(issued_at=data.get("issued_at", 0.0), last_used_at=0.0)
        return pair, times

    def save_access(self, pair: TokenPair, now: float) -> SessionTimes:
        self._secrets.set(self._ref("access_token"),
                          json.dumps({"token": pair.token, "secret": pair.secret, "issued_at": now}))
        times = SessionTimes(issued_at=now, last_used_at=now)
        self.save_times(times)
        return times

    def save_times(self, times: SessionTimes) -> None:
        ensure_private_dir(self._times_path.parent)
        body = {"issued_at": times.issued_at, "last_used_at": times.last_used_at, "invalid": times.invalid}
        write_private_file(self._times_path, json.dumps(body).encode())

    def clear_access(self) -> None:
        self._secrets.delete(self._ref("access_token"))
        self._times_path.unlink(missing_ok=True)

    # request token ---------------------------------------------------------

    def save_request(self, pair: TokenPair, now: float) -> None:
        self._secrets.set(self._ref("request_token"),
                          json.dumps({"token": pair.token, "secret": pair.secret, "issued_at": now}))

    def load_request(self, now: float) -> TokenPair | None:
        raw = self._secrets.get(self._ref("request_token"))
        if not raw:
            return None
        data = json.loads(raw)
        if now - data.get("issued_at", 0.0) > REQUEST_TOKEN_TTL:
            return None
        return TokenPair(data["token"], data["secret"])

    def clear_request(self) -> None:
        self._secrets.delete(self._ref("request_token"))


def describe_times(times: SessionTimes | None, now: float) -> dict:
    if times is None:
        return {"status": TokenStatus.ABSENT.value}
    status = times.status(now)
    return {
        "status": status.value,
        "issued_at": iso_utc(times.issued_at),
        "last_used_at": iso_utc(times.last_used_at) if times.last_used_at else None,
        "expires_at": iso_utc(times.expires_at()),
        "expires_at_eastern": datetime.fromtimestamp(times.expires_at(), tz=EASTERN).isoformat(),
        "idle_after": iso_utc(times.last_used_at + IDLE_LIMIT) if times.last_used_at else None,
    }

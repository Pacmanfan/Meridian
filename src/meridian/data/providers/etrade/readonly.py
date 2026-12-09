"""The read-only guard (MER-ACQ-010).

Every request the E*TRADE client sends passes through :class:`ReadOnlyTransport`,
which refuses anything that is not a GET to one of the documented read
endpoints below, before any network I/O. Order preview, placement, change and
cancellation, alerts, and any other path are refused. Meridian contains no code
that builds an order request.
"""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from meridian.platform.http import HttpRequest, HttpResponse, Transport

ALLOWED_HOSTS = frozenset({"api.etrade.com", "apisb.etrade.com"})

_KEY = r"[A-Za-z0-9_-]+"
_JSON = r"(?:\.json)?"
ALLOWED_PATHS = tuple(re.compile(p) for p in (
    r"/oauth/(?:request_token|access_token|renew_access_token|revoke_access_token)",
    rf"/v1/accounts/list{_JSON}",
    rf"/v1/accounts/{_KEY}/balance{_JSON}",
    rf"/v1/accounts/{_KEY}/portfolio{_JSON}",
    rf"/v1/accounts/{_KEY}/transactions{_JSON}",
    rf"/v1/accounts/{_KEY}/transactions/[0-9]+{_JSON}",
    rf"/v1/accounts/{_KEY}/orders{_JSON}",
    rf"/v1/market/quote/[A-Za-z0-9.,:%_-]+{_JSON}",
))


class ReadOnlyViolation(PermissionError):
    pass


def check_read_only(method: str, url: str) -> None:
    parts = urlsplit(url)
    if method.upper() != "GET":
        raise ReadOnlyViolation(f"refused {method.upper()}: the E*TRADE integration is read-only")
    if parts.scheme != "https" or (parts.hostname or "") not in ALLOWED_HOSTS:
        raise ReadOnlyViolation("refused: not an E*TRADE API host over HTTPS")
    if not any(p.fullmatch(parts.path) for p in ALLOWED_PATHS):
        raise ReadOnlyViolation("refused: path is not a documented read-only E*TRADE endpoint")


class ReadOnlyTransport:
    def __init__(self, inner: Transport) -> None:
        self._inner = inner

    def send(self, request: HttpRequest, timeout: float) -> HttpResponse:
        check_read_only(request.method, request.url)
        if request.body:
            raise ReadOnlyViolation("refused: read requests carry no body")
        return self._inner.send(request, timeout)

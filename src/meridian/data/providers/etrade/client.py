"""The E*TRADE API client: OAuth sign-in and the read-only calls.

Every request goes through :class:`~meridian.data.providers.etrade.readonly.ReadOnlyTransport`
and the shared rate limiter. E*TRADE publishes no rate limit, so the default
applies: one request every two seconds, one in flight, and a daily budget.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable, Iterator
from urllib.parse import quote, urlencode

from meridian.platform.clock import Clock
from meridian.platform.http import HttpClient, HttpRequest, HttpResponse, RetryPolicy
from meridian.platform.ratelimit import RateLimitPolicy
from meridian.platform.redaction import REDACTOR
from meridian.data.providers.etrade import normalize
from meridian.data.providers.etrade.oauth import (
    ConsumerCredentials, authorization_header, parse_token_response)
from meridian.data.providers.etrade.session import (
    EASTERN, SessionTimes, TokenPair, TokenStatus, TokenStore, describe_times)

RATE_LIMIT = RateLimitPolicy.unpublished("etrade", daily_budget=2000)


def html_not_found(response: HttpResponse) -> bool:
    """E*TRADE's API answers in JSON or XML, errors included. A 404 that is an
    HTML server page is a routing failure, not an answer: on 2026-12-09 the
    sandbox returned one for about one request in five, on every endpoint, and
    the same request then succeeded. It is retried like a 503."""
    return response.status == 404 and response.headers.get("content-type", "").lower().startswith("text/html")


RETRY = RetryPolicy(transient=html_not_found)
MAX_PAGES = 100
QUOTE_BATCH = 25


@dataclass(frozen=True)
class EtradeEnvironment:
    name: str
    api_base: str
    oauth_base: str
    authorize_url: str = "https://us.etrade.com/e/t/etws/authorize"


ENVIRONMENTS = {
    "sandbox": EtradeEnvironment("sandbox", "https://apisb.etrade.com", "https://api.etrade.com"),
    "production": EtradeEnvironment("production", "https://api.etrade.com", "https://api.etrade.com"),
}


class EtradeError(RuntimeError):
    pass


class ReauthorizationRequired(EtradeError):
    """The user must sign in to E*TRADE again (``meridian etrade login``)."""


class EtradeApiError(EtradeError):
    def __init__(self, description: str, status: int, code: str | None, message: str | None) -> None:
        detail = f"HTTP {status}" + (f", E*TRADE error {code}" if code else "")
        if message:
            detail += f": {message}"
        super().__init__(REDACTOR.redact(f"{description}: {detail}"))
        self.status = status
        self.code = code


def _error_detail(body: bytes) -> tuple[str | None, str | None]:
    text = body.decode("utf-8", "replace")[:2000]
    code = re.search(r'<code>\s*([^<]+?)\s*</code>|"code"\s*:\s*"?(\w+)', text)
    message = re.search(r'<message>\s*([^<]+?)\s*</message>|"message"\s*:\s*"([^"]*)"'
                        r'|oauth_problem=([A-Za-z_]+)', text)
    pick = lambda m: next((g for g in m.groups() if g), None) if m else None  # noqa: E731
    return pick(code), pick(message)


@dataclass
class Page:
    """One response of a read call. ``endpoint`` and ``query`` contain no
    identifiers and are safe to store; ``sequence`` numbers pages of one call."""
    endpoint: str
    query: dict
    response: HttpResponse
    payload: dict
    sequence: int = 0


def eastern_date(epoch_seconds: float) -> str:
    """MMDDYYYY in US Eastern time, the date format of E*TRADE's history calls."""
    return datetime.fromtimestamp(epoch_seconds, tz=EASTERN).strftime("%m%d%Y")


class EtradeClient:
    ACCOUNTS = "/v1/accounts/list.json"
    BALANCE = "/v1/accounts/{accountIdKey}/balance.json"
    PORTFOLIO = "/v1/accounts/{accountIdKey}/portfolio.json"
    ORDERS = "/v1/accounts/{accountIdKey}/orders.json"
    TRANSACTIONS = "/v1/accounts/{accountIdKey}/transactions.json"
    QUOTES = "/v1/market/quote/{symbols}.json"

    def __init__(self, environment: EtradeEnvironment, consumer: ConsumerCredentials,
                 tokens: TokenStore, http: HttpClient, clock: Clock) -> None:
        self.environment = environment
        self._consumer = consumer
        self._tokens = tokens
        self._http = http
        self._clock = clock
        REDACTOR.register(consumer.key)
        REDACTOR.register(consumer.secret)

    # -- signing --------------------------------------------------------------

    def _signed(self, url: str, token: TokenPair | None,
                extra: dict[str, str] | None = None) -> Callable[[], HttpRequest]:
        def build() -> HttpRequest:
            header = authorization_header(
                "GET", url, self._consumer, token=token.token if token else None,
                token_secret=token.secret if token else "", extra=extra,
                timestamp=int(self._clock.now()))
            return HttpRequest("GET", url, {"Authorization": header, "Accept": "application/json"})
        return build

    def _oauth(self, name: str, token: TokenPair | None,
               extra: dict[str, str] | None = None) -> HttpResponse:
        url = f"{self.environment.oauth_base}/oauth/{name}"
        response = self._http.send(self._signed(url, token, extra), f"GET /oauth/{name}")
        if response.status != 200:
            code, message = _error_detail(response.body)
            if response.status == 401 and token is not None:
                raise ReauthorizationRequired(
                    REDACTOR.redact(f"E*TRADE refused /oauth/{name} (HTTP 401{', ' + message if message else ''})"))
            raise EtradeApiError(f"GET /oauth/{name}", response.status, code, message)
        return response

    # -- OAuth lifecycle ----------------------------------------------------------

    def fetch_request_token(self) -> tuple[TokenPair, bool]:
        """Step 1 of sign-in, also the credential check: E*TRADE issues a request
        token only for a valid consumer key and signature. No account is read."""
        data = parse_token_response(self._oauth("request_token", None, {"oauth_callback": "oob"}).body)
        if "oauth_token" not in data or "oauth_token_secret" not in data:
            raise EtradeError("E*TRADE answered the request-token call without a token")
        pair = TokenPair(data["oauth_token"], data["oauth_token_secret"])
        REDACTOR.register(pair.token)
        REDACTOR.register(pair.secret)
        return pair, data.get("oauth_callback_confirmed") == "true"

    def authorize_url(self, request: TokenPair) -> str:
        return (f"{self.environment.authorize_url}?key={quote(self._consumer.key, safe='')}"
                f"&token={quote(request.token, safe='')}")

    def begin_authorization(self) -> str:
        """Get a request token, keep it for five minutes, return the sign-in page URL."""
        pair, _ = self.fetch_request_token()
        self._tokens.save_request(pair, self._clock.now())
        return self.authorize_url(pair)

    def complete_authorization(self, verifier: str) -> dict:
        verifier = verifier.strip()
        if not re.fullmatch(r"[A-Za-z0-9]{1,64}", verifier):
            raise EtradeError("the verification code should be letters and digits only")
        request = self._tokens.load_request(self._clock.now())
        if request is None:
            raise ReauthorizationRequired(
                "no sign-in is pending, or it is older than E*TRADE's five-minute limit: start again")
        data = parse_token_response(self._oauth("access_token", request, {"oauth_verifier": verifier}).body)
        if "oauth_token" not in data or "oauth_token_secret" not in data:
            raise EtradeError("E*TRADE answered the access-token call without a token")
        pair = TokenPair(data["oauth_token"], data["oauth_token_secret"])
        REDACTOR.register(pair.token)
        REDACTOR.register(pair.secret)
        times = self._tokens.save_access(pair, self._clock.now())
        self._tokens.clear_request()
        return describe_times(times, self._clock.now())

    def renew(self) -> dict:
        pair, times = self._tokens.load_access()
        if pair is None or times is None:
            raise ReauthorizationRequired("not signed in to E*TRADE")
        status = times.status(self._clock.now())
        if status in (TokenStatus.EXPIRED, TokenStatus.INVALID):
            raise ReauthorizationRequired(f"the E*TRADE session is {status.value}: sign in again")
        try:
            self._oauth("renew_access_token", pair)
        except ReauthorizationRequired:
            times.invalid = True
            self._tokens.save_times(times)
            raise
        times.last_used_at = self._clock.now()
        self._tokens.save_times(times)
        return describe_times(times, self._clock.now())

    def revoke(self) -> None:
        pair, _ = self._tokens.load_access()
        if pair is not None:
            try:
                self._oauth("revoke_access_token", pair)
            finally:
                self._tokens.clear_access()

    def token_status(self) -> dict:
        _, times = self._tokens.load_access()
        return describe_times(times, self._clock.now())

    def _usable_token(self) -> tuple[TokenPair, SessionTimes]:
        pair, times = self._tokens.load_access()
        if pair is None or times is None:
            raise ReauthorizationRequired("not signed in to E*TRADE: run 'meridian etrade login'")
        status = times.status(self._clock.now())
        if status is TokenStatus.EXPIRED:
            raise ReauthorizationRequired(
                "the E*TRADE session ended at midnight US Eastern time: run 'meridian etrade login'")
        if status is TokenStatus.INVALID:
            raise ReauthorizationRequired("E*TRADE rejected the session: run 'meridian etrade login'")
        if status is TokenStatus.IDLE:
            self.renew()
            pair, times = self._tokens.load_access()
        return pair, times

    # -- read calls -------------------------------------------------------------

    def get(self, endpoint: str, path_params: dict[str, str] | None = None,
            query: dict[str, str] | None = None) -> Page:
        path = endpoint.format(**{k: quote(str(v), safe=",:") for k, v in (path_params or {}).items()})
        url = self.environment.api_base + path
        if query:
            url += "?" + urlencode(sorted(query.items()))
        description = f"GET {endpoint}"
        pair, times = self._usable_token()
        response = self._http.send(self._signed(url, pair), description)
        if response.status == 401:
            # Inactive by E*TRADE's clock rather than ours: renew once, then retry.
            self.renew()
            pair, times = self._tokens.load_access()
            response = self._http.send(self._signed(url, pair), description)
            if response.status == 401:
                times.invalid = True
                self._tokens.save_times(times)
                raise ReauthorizationRequired("E*TRADE rejected the session: run 'meridian etrade login'")
        if response.status not in (200, 204):
            code, message = _error_detail(response.body)
            raise EtradeApiError(description, response.status, code, message)
        times.last_used_at = self._clock.now()
        self._tokens.save_times(times)
        payload = response.json() if response.status == 200 and response.body.strip() else {}
        if not isinstance(payload, dict):
            raise EtradeError(f"{description}: unexpected response shape")
        return Page(endpoint, dict(query or {}), response, payload)

    def list_accounts(self) -> Page:
        return self.get(self.ACCOUNTS)

    def balance(self, account_key: str) -> Page:
        return self.get(self.BALANCE, {"accountIdKey": account_key},
                        {"instType": "BROKERAGE", "realTimeNAV": "true"})

    def portfolio(self, account_key: str) -> Iterator[Page]:
        page_number = 1
        while page_number <= MAX_PAGES:
            page = self.get(self.PORTFOLIO, {"accountIdKey": account_key},
                            {"count": "50", "pageNumber": str(page_number)})
            page.sequence = page_number - 1
            yield page
            if not page.payload or page_number >= normalize.portfolio_total_pages(page.payload):
                return
            page_number += 1

    def _marker_pages(self, endpoint: str, account_key: str, query: dict[str, str],
                      next_marker: Callable[[dict], str | None]) -> Iterator[Page]:
        marker: str | None = None
        for sequence in range(MAX_PAGES):
            q = dict(query)
            if marker:
                q["marker"] = marker
            page = self.get(endpoint, {"accountIdKey": account_key}, q)
            page.sequence = sequence
            yield page
            following = next_marker(page.payload) if page.payload else None
            if not following or following == marker:
                return
            marker = following

    def orders(self, account_key: str, start: float, end: float) -> Iterator[Page]:
        query = {"count": "100", "fromDate": eastern_date(start), "toDate": eastern_date(end)}
        return self._marker_pages(self.ORDERS, account_key, query, normalize.orders_marker)

    def transactions(self, account_key: str, start: float, end: float) -> Iterator[Page]:
        query = {"count": "50", "startDate": eastern_date(start), "endDate": eastern_date(end),
                 "sortOrder": "ASC"}
        return self._marker_pages(self.TRANSACTIONS, account_key, query, normalize.transactions_marker)

    def quotes(self, symbols: list[str]) -> Iterator[Page]:
        cleaned = [s.strip().upper() for s in symbols if s.strip()]
        for sequence, start in enumerate(range(0, len(cleaned), QUOTE_BATCH)):
            batch = cleaned[start:start + QUOTE_BATCH]
            for symbol in batch:
                if not re.fullmatch(r"[A-Z0-9.:_-]{1,40}", symbol):
                    raise EtradeError(f"not a valid symbol: {symbol!r}")
            page = self.get(self.QUOTES, {"symbols": ",".join(batch)}, {"detailFlag": "ALL"})
            page.sequence = sequence
            yield page


def history_window(now: float, days: int) -> tuple[float, float]:
    """``days`` back from ``now``, never past E*TRADE's two years of history."""
    days = max(1, min(days, 729))
    return (now - timedelta(days=days).total_seconds(), now)

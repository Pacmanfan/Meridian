"""Read-only brokerage access (MER-ACQ-010): nothing that could change an
account can be sent, and no such request exists in the code."""

import re
import unittest
from pathlib import Path

from meridian.data.providers.etrade.readonly import ReadOnlyTransport, ReadOnlyViolation, check_read_only
from meridian.platform.http import HttpRequest
from tests.fakes import FakeTransport, response

SRC = Path(__file__).resolve().parent.parent / "src"

ALLOWED = (
    "https://api.etrade.com/oauth/request_token",
    "https://api.etrade.com/oauth/access_token",
    "https://api.etrade.com/oauth/renew_access_token",
    "https://api.etrade.com/oauth/revoke_access_token",
    "https://apisb.etrade.com/v1/accounts/list.json",
    "https://api.etrade.com/v1/accounts/list",
    "https://api.etrade.com/v1/accounts/dBZOKt9x-_Q/balance.json?instType=BROKERAGE",
    "https://api.etrade.com/v1/accounts/dBZOKt9x/portfolio.json?pageNumber=2",
    "https://api.etrade.com/v1/accounts/dBZOKt9x/orders.json?marker=abc",
    "https://api.etrade.com/v1/accounts/dBZOKt9x/transactions.json",
    "https://api.etrade.com/v1/accounts/dBZOKt9x/transactions/123456",
    "https://api.etrade.com/v1/market/quote/AAPL,MSFT,BRK.B.json?detailFlag=ALL",
)

REFUSED = (
    ("GET", "https://api.etrade.com/v1/accounts/k/orders/preview"),
    ("GET", "https://api.etrade.com/v1/accounts/k/orders/place"),
    ("GET", "https://api.etrade.com/v1/accounts/k/orders/cancel"),
    ("GET", "https://api.etrade.com/v1/accounts/k/orders/change/preview"),
    ("GET", "https://api.etrade.com/v1/accounts/k/orders/123/change/place"),
    ("GET", "https://api.etrade.com/v1/accounts/list/../k/orders/place"),
    ("GET", "https://api.etrade.com/v1/user/alerts"),
    ("GET", "https://api.etrade.com/v1/market/optionchains"),
    ("POST", "https://api.etrade.com/v1/accounts/k/orders/preview"),
    ("POST", "https://api.etrade.com/v1/accounts/list.json"),
    ("PUT", "https://api.etrade.com/v1/accounts/k/orders/place"),
    ("DELETE", "https://api.etrade.com/v1/accounts/k/orders.json"),
    ("GET", "http://api.etrade.com/v1/accounts/list.json"),
    ("GET", "https://api.etrade.com.example.test/v1/accounts/list.json"),
    ("GET", "https://example.test/v1/accounts/list.json"),
)


class ReadOnlyGuardTest(unittest.TestCase):
    def test_documented_reads_pass(self):
        for url in ALLOWED:
            check_read_only("GET", url)

    def test_everything_else_is_refused_before_sending(self):
        inner = FakeTransport().add(r".*", response(200, "{}"))
        guarded = ReadOnlyTransport(inner)
        for method, url in REFUSED:
            with self.assertRaises(ReadOnlyViolation, msg=f"{method} {url}"):
                guarded.send(HttpRequest(method, url), 10)
        self.assertEqual(inner.requests, [], "no refused request reached the network")

    def test_request_with_body_is_refused(self):
        guarded = ReadOnlyTransport(FakeTransport())
        with self.assertRaises(ReadOnlyViolation):
            guarded.send(HttpRequest("GET", ALLOWED[4], body=b"{}"), 10)

    def test_no_order_mutation_code_exists(self):
        pattern = re.compile(r"orders/(?:preview|place|cancel|change)|PlaceOrderRequest|PreviewOrderRequest"
                             r"|CancelOrderRequest|clientOrderId", re.IGNORECASE)
        offenders = [str(p.relative_to(SRC)) for p in SRC.rglob("*.py") if pattern.search(p.read_text())]
        self.assertEqual(offenders, [])

    def test_only_get_requests_are_built(self):
        offenders = []
        for path in SRC.rglob("*.py"):
            for match in re.finditer(r'HttpRequest\(\s*"(\w+)"', path.read_text()):
                if match.group(1) != "GET":
                    offenders.append(f"{path.name}: {match.group(1)}")
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()

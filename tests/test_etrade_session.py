"""The E*TRADE token lifecycle (MER-ACQ-011): midnight Eastern expiry, two-hour
idle renewal, five-minute request tokens, rejection handling."""

import unittest
from datetime import datetime, timezone
from urllib.parse import parse_qsl, urlsplit

from meridian.data.providers.etrade.client import ReauthorizationRequired
from meridian.data.providers.etrade.session import (
    EASTERN, SessionTimes, TokenPair, TokenStatus, eastern_day_end)
from tests.fakes import ACCESS_TOKEN, CONSUMER_KEY, Harness, response


def utc(*args):
    return datetime(*args, tzinfo=timezone.utc).timestamp()


class ExpiryRulesTest(unittest.TestCase):
    def test_expires_at_midnight_eastern(self):
        issued = utc(2026, 12, 8, 15, 0)  # 10:00 EST
        self.assertEqual(eastern_day_end(issued), utc(2026, 12, 9, 5, 0))  # 00:00 EST
        late = utc(2026, 12, 9, 4, 59)  # 23:59 EST on the 8th
        self.assertEqual(eastern_day_end(late), utc(2026, 12, 9, 5, 0))

    def test_expiry_across_daylight_saving_changes(self):
        # 2026-03-08 is the spring change: the next midnight is 00:00 EDT (UTC-4).
        self.assertEqual(eastern_day_end(utc(2026, 3, 8, 15, 0)), utc(2026, 3, 9, 4, 0))
        # 2026-11-01 is the autumn change: the next midnight is 00:00 EST (UTC-5).
        self.assertEqual(eastern_day_end(utc(2026, 11, 1, 15, 0)), utc(2026, 11, 2, 5, 0))
        self.assertEqual(datetime.fromtimestamp(eastern_day_end(utc(2026, 7, 1, 12)), EASTERN).hour, 0)

    def test_status_progression(self):
        issued = utc(2026, 12, 8, 15, 0)
        times = SessionTimes(issued_at=issued, last_used_at=issued)
        self.assertIs(times.status(issued + 3600), TokenStatus.ACTIVE)
        self.assertIs(times.status(issued + 2 * 3600 - 4 * 60), TokenStatus.IDLE)  # renewed early
        self.assertIs(times.status(utc(2026, 12, 9, 5, 0)), TokenStatus.EXPIRED)
        times.invalid = True
        self.assertIs(times.status(issued + 60), TokenStatus.INVALID)


class ClientLifecycleTest(unittest.TestCase):
    def setUp(self):
        self.h = Harness(signed_in=False)
        self.client = self.h.service._broker("etrade").client("sandbox")  # noqa: SLF001

    def tearDown(self):
        self.h.cleanup()

    def test_sign_in_flow(self):
        url = self.client.begin_authorization()
        self.assertTrue(url.startswith("https://us.etrade.com/e/t/etws/authorize?key="))
        self.assertIn(CONSUMER_KEY, url)
        request_token_call = self.h.transport.requests[0]
        self.assertIn('oauth_callback="oob"', request_token_call.headers["Authorization"])
        self.assertTrue(request_token_call.url.startswith("https://api.etrade.com/oauth/request_token"))
        status = self.client.complete_authorization("AB12C")
        self.assertEqual(status["status"], "active")
        access_call = self.h.transport.requests[1]
        self.assertIn('oauth_verifier="AB12C"', access_call.headers["Authorization"])
        pair, _ = self.h.tokens.load_access()
        self.assertEqual(pair.token, ACCESS_TOKEN)
        self.assertIsNone(self.h.tokens.load_request(self.h.clock.now()), "request token cleared")

    def test_verifier_after_five_minutes_is_refused(self):
        self.client.begin_authorization()
        self.h.clock.advance(5 * 60 + 1)
        with self.assertRaises(ReauthorizationRequired):
            self.client.complete_authorization("AB12C")
        self.assertEqual(len(self.h.transport.requests), 1, "no access-token call was made")

    def test_verifier_format_checked(self):
        self.client.begin_authorization()
        with self.assertRaises(Exception):
            self.client.complete_authorization("12 34&x=y")

    def test_not_signed_in_sends_nothing(self):
        with self.assertRaises(ReauthorizationRequired):
            self.client.list_accounts()
        self.assertEqual(self.h.transport.requests, [])

    def test_expired_session_sends_nothing(self):
        self.h.tokens.save_access(TokenPair("t" * 12, "s" * 12), self.h.clock.now())
        self.h.clock.advance(15 * 3600)  # past midnight Eastern
        with self.assertRaises(ReauthorizationRequired) as ctx:
            self.client.list_accounts()
        self.assertIn("midnight", str(ctx.exception))
        self.assertEqual(self.h.transport.requests, [])

    def test_idle_session_is_renewed_before_the_request(self):
        self.h.tokens.save_access(TokenPair("t" * 12, "s" * 12), self.h.clock.now())
        self.h.clock.advance(2 * 3600 + 60)
        self.client.list_accounts()
        self.assertEqual(self.h.transport.paths(), ["/oauth/renew_access_token", "/v1/accounts/list.json"])
        _, times = self.h.tokens.load_access()
        self.assertEqual(times.last_used_at, self.h.clock.now())

    def test_rejected_token_is_renewed_once_then_marked_invalid(self):
        self.h.tokens.save_access(TokenPair("t" * 12, "s" * 12), self.h.clock.now())
        self.h.transport.add(r"/v1/accounts/list\.json", response(401, "<Error><message>oauth_problem=token_expired</message></Error>"))
        self.h.transport.add(r"/oauth/renew_access_token", response(401, "oauth_problem=token_rejected"))
        with self.assertRaises(ReauthorizationRequired):
            self.client.list_accounts()
        _, times = self.h.tokens.load_access()
        self.assertTrue(times.invalid)
        self.assertEqual(self.client.token_status()["status"], "invalid")

    def test_rejected_token_recovers_after_renewal(self):
        self.h.tokens.save_access(TokenPair("t" * 12, "s" * 12), self.h.clock.now())
        self.h.transport.add(r"/v1/accounts/list\.json", response(401, ""), response(200, {"AccountListResponse": {"Accounts": {}}}))
        page = self.client.list_accounts()
        self.assertEqual(page.response.status, 200)
        self.assertEqual(self.h.transport.paths(),
                         ["/v1/accounts/list.json", "/oauth/renew_access_token", "/v1/accounts/list.json"])

    def test_logout_revokes_and_forgets(self):
        self.h.tokens.save_access(TokenPair("t" * 12, "s" * 12), self.h.clock.now())
        self.client.revoke()
        self.assertEqual(self.h.transport.paths(), ["/oauth/revoke_access_token"])
        self.assertEqual(self.client.token_status()["status"], "absent")

    def test_signed_data_request(self):
        self.h.tokens.save_access(TokenPair("t" * 12, "s" * 12), self.h.clock.now())
        self.h.transport.add(r"/v1/accounts/ABCkey_1/balance\.json", response(200, {"BalanceResponse": {}}))
        self.client.balance("ABCkey_1")
        req = self.h.transport.requests[0]
        self.assertTrue(req.url.startswith("https://apisb.etrade.com/v1/accounts/ABCkey_1/balance.json?"))
        self.assertEqual(dict(parse_qsl(urlsplit(req.url).query)), {"instType": "BROKERAGE", "realTimeNAV": "true"})
        self.assertIn("oauth_signature=", req.headers["Authorization"])
        self.assertEqual(req.headers["Accept"], "application/json")


if __name__ == "__main__":
    unittest.main()

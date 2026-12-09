"""Retries, backoff and Retry-After handling (MER-ACQ-003)."""

import email.utils
import random
import tempfile
import unittest
from pathlib import Path

from meridian.platform.http import (
    HttpClient, HttpRequest, RetriesExhausted, RetryPolicy, parse_retry_after)
from meridian.platform.ratelimit import RateLimitPolicy, RateLimiter
from tests.fakes import FakeClock, FakeTransport, network_failure, response

POLICY = RateLimitPolicy("h", min_interval=0.0)


class HttpClientTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.clock = FakeClock()
        self.limiter = RateLimiter(Path(self._tmp.name), self.clock)
        self.transport = FakeTransport()

    def tearDown(self):
        self._tmp.cleanup()

    def client(self, **retry):
        return HttpClient(self.transport, self.limiter, POLICY, "p", self.clock,
                          retry=RetryPolicy(**retry), rng=random.Random(7))

    def send(self, client):
        return client.send(lambda: HttpRequest("GET", "https://example.test/data"), "GET /data")

    def test_429_honours_retry_after_seconds(self):
        self.transport.add(r"/data", response(429, "slow down", {"Retry-After": "30"}), response(200, "ok"))
        client = self.client()
        start = self.clock.now()
        self.assertEqual(self.send(client).status, 200)
        self.assertGreaterEqual(self.clock.now() - start, 30.0)
        self.assertEqual((client.stats.requests, client.stats.throttled), (2, 1))
        self.assertEqual(self.limiter.status(POLICY)["throttle_events"], 1)

    def test_429_honours_retry_after_http_date(self):
        when = email.utils.formatdate(self.clock.now() + 120, usegmt=True)
        self.transport.add(r"/data", response(429, "", {"Retry-After": when}), response(200, "ok"))
        start = self.clock.now()
        self.send(self.client())
        self.assertGreaterEqual(self.clock.now() - start, 119.0)

    def test_server_errors_are_retried_with_backoff(self):
        self.transport.add(r"/data", response(503), response(502), response(200, "ok"))
        start = self.clock.now()
        client = self.client(base_delay=1.0)
        self.assertEqual(self.send(client).status, 200)
        waited = self.clock.now() - start
        # attempt 1 waits 0.5..1 s, attempt 2 waits 1..2 s
        self.assertTrue(1.5 <= waited <= 3.0, waited)
        self.assertEqual(client.stats.retries, 2)

    def test_network_failures_are_retried(self):
        self.transport.add(r"/data", network_failure(), response(200, "ok"))
        self.assertEqual(self.send(self.client()).status, 200)

    def test_gives_up_after_max_attempts_without_leaking_the_url(self):
        self.transport.add(r"/data", response(500))
        with self.assertRaises(RetriesExhausted) as ctx:
            self.send(self.client(max_attempts=3))
        self.assertEqual(len(self.transport.requests), 3)
        self.assertIn("GET /data", str(ctx.exception))
        self.assertNotIn("example.test", str(ctx.exception))

    def test_client_errors_are_not_retried(self):
        self.transport.add(r"/data", response(400, "bad"))
        self.assertEqual(self.send(self.client()).status, 400)
        self.assertEqual(len(self.transport.requests), 1)

    def test_adapter_named_transient_answers_are_retried(self):
        html_404 = lambda r: r.status == 404 and r.headers.get("content-type", "").startswith("text/html")  # noqa: E731
        self.transport.add(r"/data", response(404, "<html>", {"Content-Type": "text/html"}), response(200, "ok"))
        client = self.client(transient=html_404)
        self.assertEqual(self.send(client).status, 200)
        self.assertEqual(client.stats.retries, 1)
        # without the adapter's rule a 404 is an answer, not retried
        self.transport.add(r"/data", response(404, "<html>", {"Content-Type": "text/html"}))
        self.assertEqual(self.send(self.client()).status, 404)

    def test_backoff_grows_exponentially_with_jitter_and_cap(self):
        policy = RetryPolicy(base_delay=1.0, max_delay=8.0)
        rng = random.Random(1)
        for attempt, ceiling in ((1, 1.0), (2, 2.0), (3, 4.0), (4, 8.0), (6, 8.0)):
            for _ in range(20):
                delay = policy.backoff(attempt, rng)
                self.assertTrue(ceiling / 2 <= delay <= ceiling, (attempt, delay))

    def test_parse_retry_after(self):
        self.assertEqual(parse_retry_after("12", 0.0), 12.0)
        self.assertIsNone(parse_retry_after("soon", 0.0))
        self.assertIsNone(parse_retry_after(None, 0.0))

    def test_retry_after_is_capped(self):
        self.transport.add(r"/data", response(503, "", {"Retry-After": "100000"}), response(200, "ok"))
        start = self.clock.now()
        self.send(self.client(max_retry_after=900.0))
        self.assertLessEqual(self.clock.now() - start, 901.0)


class ContentEncodingTest(unittest.TestCase):
    def test_gzip_bodies_are_decoded_and_the_header_dropped(self):
        import gzip

        from meridian.platform.http import TransportError, decode_content

        headers, body = decode_content({"content-encoding": "gzip", "content-length": "31",
                                        "content-type": "application/json"}, gzip.compress(b'{"a": 1}'))
        self.assertEqual((headers, body), ({"content-type": "application/json"}, b'{"a": 1}'))
        self.assertEqual(decode_content({"content-type": "text/plain"}, b"x"), ({"content-type": "text/plain"}, b"x"))
        with self.assertRaises(TransportError):  # a damaged answer is retried like a network failure
            decode_content({"content-encoding": "gzip"}, b"not gzip")


if __name__ == "__main__":
    unittest.main()

"""The shared rate limiter and acquisition pause (MER-ACQ-002..004)."""

import tempfile
import unittest
from pathlib import Path

from meridian.platform.control import AcquisitionControl, AcquisitionPaused
from meridian.platform.ratelimit import RateLimitPolicy, RateLimiter
from tests.fakes import FakeClock


class RateLimiterTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.state = Path(self._tmp.name)
        self.clock = FakeClock()
        self.control = AcquisitionControl(self.state, self.clock)
        self.limiter = RateLimiter(self.state, self.clock, self.control)

    def tearDown(self):
        self._tmp.cleanup()

    def take(self, policy, limiter=None, provider="p"):
        limiter = limiter or self.limiter
        lease = limiter.acquire(policy, provider)
        limiter.release(policy, lease, "ok")
        return lease

    def test_unpublished_default_spaces_requests_two_seconds(self):
        policy = RateLimitPolicy.unpublished("p")
        self.assertEqual((policy.min_interval, policy.max_concurrent), (2.0, 1))
        first = self.take(policy)
        second = self.take(policy)
        self.assertGreaterEqual(second.granted_at - first.granted_at, 2.0)

    def test_window_limit(self):
        policy = RateLimitPolicy("w", min_interval=0.0, windows=((3, 60.0),))
        grants = [self.take(policy).granted_at for _ in range(4)]
        self.assertEqual(grants[0], grants[2])
        self.assertGreaterEqual(grants[3] - grants[0], 60.0)

    def test_budget_is_shared_between_limiter_instances(self):
        # Two jobs (two limiter objects, as in two processes) draw on one ledger.
        other = RateLimiter(self.state, self.clock, self.control)
        policy = RateLimitPolicy.unpublished("shared")
        a = self.take(policy, self.limiter)
        b = self.take(policy, other)
        c = self.take(policy, self.limiter)
        self.assertGreaterEqual(b.granted_at - a.granted_at, 2.0)
        self.assertGreaterEqual(c.granted_at - b.granted_at, 2.0)

    def test_concurrency_limit_and_abandoned_lease_expiry(self):
        policy = RateLimitPolicy("c", min_interval=0.0, max_concurrent=1, lease_seconds=10.0)
        held = self.limiter.acquire(policy, "p")  # never released, like a crashed request
        second = self.limiter.acquire(policy, "p")
        self.assertGreaterEqual(second.granted_at - held.granted_at, 10.0)

    def test_throttling_blocks_scope_and_slows_down(self):
        policy = RateLimitPolicy.unpublished("t")
        lease = self.limiter.acquire(policy, "p")
        self.limiter.release(policy, lease, "throttled", retry_after=30.0)
        status = self.limiter.status(policy)
        self.assertEqual(status["throttle_events"], 1)
        self.assertEqual(status["effective_interval_seconds"], 4.0)
        nxt = self.take(policy)
        self.assertGreaterEqual(nxt.granted_at - lease.granted_at, 30.0)
        # Repeated throttling keeps doubling the spacing, up to the cap.
        for _ in range(6):
            lease = self.limiter.acquire(policy, "p")
            self.limiter.release(policy, lease, "throttled", retry_after=1.0)
        self.assertEqual(self.limiter.status(policy)["effective_interval_seconds"], 2.0 * policy.max_penalty)

    def test_throttling_without_retry_after_uses_default_block(self):
        policy = RateLimitPolicy("d", min_interval=0.0, default_block=60.0)
        lease = self.limiter.acquire(policy, "p")
        self.limiter.release(policy, lease, "throttled")
        self.assertGreaterEqual(self.take(policy).granted_at - lease.granted_at, 60.0)

    def test_spacing_recovers_after_successes(self):
        policy = RateLimitPolicy("r", min_interval=1.0, recovery_successes=3)
        lease = self.limiter.acquire(policy, "p")
        self.limiter.release(policy, lease, "throttled", retry_after=0.0)
        self.assertEqual(self.limiter.status(policy)["effective_interval_seconds"], 2.0)
        for _ in range(3):
            self.take(policy)
        self.assertEqual(self.limiter.status(policy)["effective_interval_seconds"], 1.0)

    def test_published_limits_used_at_half(self):
        policy = RateLimitPolicy.from_published("pub", {"minute": 60, "day": 1000})
        self.assertEqual(policy.windows, ((30, 60.0), (500, 86400.0)))
        self.assertEqual(policy.min_interval, 2.0)  # the minute window sets the spacing; the day is a budget
        self.assertEqual(RateLimitPolicy.from_published("s", {"second": 10}).min_interval, 0.2)
        with self.assertRaises(ValueError):
            RateLimitPolicy.from_published("x", {"minute": 60}, fraction=0.8)

    def test_global_and_provider_pause(self):
        policy = RateLimitPolicy("g", min_interval=0.0)
        self.control.pause(None, "operator")
        with self.assertRaises(AcquisitionPaused):
            self.limiter.acquire(policy, "p")
        self.control.resume(None)
        self.control.pause("p")
        with self.assertRaises(AcquisitionPaused):
            self.limiter.acquire(policy, "p")
        self.take(policy, provider="other")  # another provider is unaffected
        self.control.resume("p")
        self.take(policy, provider="p")

    def test_ledger_and_flags_are_private(self):
        policy = RateLimitPolicy("perm", min_interval=0.0)
        self.take(policy)
        ledger = self.state / "ratelimit" / "perm.json"
        self.assertEqual(ledger.stat().st_mode & 0o777, 0o600)
        self.assertEqual((self.state / "ratelimit").stat().st_mode & 0o777, 0o700)


if __name__ == "__main__":
    unittest.main()

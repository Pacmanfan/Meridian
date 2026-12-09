"""Credential storage and redaction (MER-ACQ-009)."""

import io
import logging
import unittest

from meridian.platform.redaction import MASK, RedactingFilter, Redactor, mask_identifier
from meridian.platform.secrets import (
    ChainSecretStore, EnvironmentSecretStore, MemorySecretStore, SecretRef, SecretStoreError)

REF = SecretRef("etrade", "sandbox", "consumer_key")


class SecretStoreTest(unittest.TestCase):
    def test_environment_variable_name(self):
        self.assertEqual(REF.env_var(), "MERIDIAN_SECRET_ETRADE_SANDBOX_CONSUMER_KEY")
        self.assertEqual(SecretRef("meridian", "local", "broker_data_key").attributes()["service"], "meridian")

    def test_environment_overrides_keyring_and_writes_go_to_keyring(self):
        redactor = Redactor()
        memory = MemorySecretStore({REF: "from-keyring-value"})
        chain = ChainSecretStore([EnvironmentSecretStore({REF.env_var(): "from-environment"}), memory], redactor)
        self.assertEqual(chain.get(REF), "from-environment")
        other = SecretRef("etrade", "sandbox", "access_token")
        chain.set(other, "new-token-value")
        self.assertEqual(memory.get(other), "new-token-value")
        # every value seen is redacted from then on
        self.assertEqual(redactor.redact("a from-environment b new-token-value"), f"a {MASK} b {MASK}")

    def test_environment_store_is_read_only(self):
        with self.assertRaises(SecretStoreError):
            EnvironmentSecretStore({}).set(REF, "x")

    def test_no_writable_store(self):
        with self.assertRaises(SecretStoreError):
            ChainSecretStore([EnvironmentSecretStore({})], Redactor()).set(REF, "value-123")


class RedactionTest(unittest.TestCase):
    def test_patterns_without_registration(self):
        r = Redactor()
        header = 'Authorization: OAuth realm="",oauth_consumer_key="abc",oauth_signature="xyz%3D"'
        self.assertEqual(r.redact(header), f"Authorization: {MASK}")
        self.assertNotIn("abc", r.redact('OAuth realm="",oauth_consumer_key="abc"'))
        url = "https://us.etrade.com/e/t/etws/authorize?key=ckey123&token=rtok456"
        self.assertEqual(r.redact(url), f"https://us.etrade.com/e/t/etws/authorize?key={MASK}&token={MASK}")
        self.assertEqual(r.redact("oauth_token=abc&oauth_token_secret=def"),
                         f"oauth_token={MASK}&oauth_token_secret={MASK}")

    def test_problem_codes_stay_readable(self):
        r = Redactor()
        self.assertEqual(r.redact("oauth_problem=consumer_key_rejected"), "oauth_problem=consumer_key_rejected")
        self.assertIn("HMAC-SHA1", r.redact("oauth_signature_method=HMAC-SHA1"))

    def test_short_values_are_not_registered(self):
        r = Redactor()
        r.register("abc")
        self.assertEqual(r.redact("abc"), "abc")

    def test_logging_filter_redacts_messages_and_tracebacks(self):
        r = Redactor()
        r.register("supersecretvalue")
        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        handler.addFilter(RedactingFilter(r))
        logger = logging.getLogger("meridian.test.redaction")
        logger.addHandler(handler)
        logger.propagate = False
        try:
            logger.warning("token is %s", "supersecretvalue")
            try:
                raise RuntimeError("failed with supersecretvalue")
            except RuntimeError:
                logger.exception("boom")
        finally:
            logger.removeHandler(handler)
        output = stream.getvalue()
        self.assertNotIn("supersecretvalue", output)
        self.assertIn(MASK, output)

    def test_mask_identifier(self):
        self.assertEqual(mask_identifier("84910000"), "****0000")
        self.assertEqual(mask_identifier("1234"), "****")
        self.assertEqual(mask_identifier(None), "")


if __name__ == "__main__":
    unittest.main()

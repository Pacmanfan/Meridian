"""The licence registry (MER-ACQ-006): Unknown is never Allowed."""

import unittest

from meridian.data.licensing import USES, LicenceTerms, LicenceViolation, Permission
from meridian.data.providers.etrade.adapter import ACCOUNT_LICENCE, DATASETS, QUOTE_LICENCE


def terms(**kw):
    base = dict(licence_id="t", provider="p", datasets=("d",), terms_url="https://example.test",
                basis="test", account_type="individual", subscriber_status="n/a")
    base.update(kw)
    return LicenceTerms(**base)


class LicenceTest(unittest.TestCase):
    def test_unstated_use_is_unknown_and_not_permitted(self):
        lic = terms()
        for use in USES:
            self.assertIs(lic.permission(use), Permission.UNKNOWN)
            self.assertFalse(lic.permits(use))
            with self.assertRaises(LicenceViolation):
                lic.require(use)

    def test_allowed_conditional_prohibited(self):
        lic = terms(permissions={"retention": Permission.ALLOWED, "local_ai": Permission.CONDITIONAL,
                                 "hosted_ai": Permission.PROHIBITED},
                    conditions={"local_ai": "on this machine only"})
        self.assertTrue(lic.permits("retention"))
        self.assertTrue(lic.permits("local_ai"))
        self.assertFalse(lic.permits("hosted_ai"))
        self.assertEqual(lic.snapshot()["hosted_ai"], "prohibited")

    def test_conditional_needs_its_condition(self):
        with self.assertRaises(ValueError):
            terms(permissions={"retention": Permission.CONDITIONAL})

    def test_unknown_use_name_rejected(self):
        with self.assertRaises(ValueError):
            terms(permissions={"resale": Permission.ALLOWED})
        with self.assertRaises(ValueError):
            terms().permission("resale")

    def test_etrade_registry(self):
        self.assertTrue(ACCOUNT_LICENCE.permits("retention"))
        self.assertIn("encrypted", ACCOUNT_LICENCE.conditions["retention"])
        for use in USES:
            if use != "retention":
                self.assertIs(ACCOUNT_LICENCE.permission(use), Permission.UNKNOWN, use)
            self.assertIs(QUOTE_LICENCE.permission(use), Permission.UNKNOWN, use)
        self.assertTrue(ACCOUNT_LICENCE.unresolved)
        archived = {d.dataset_id: d.archived for d in DATASETS}
        self.assertFalse(archived["quotes"])
        self.assertTrue(all(v for k, v in archived.items() if k != "quotes"))
        self.assertEqual(set(ACCOUNT_LICENCE.to_dict()["permissions"]), set(USES))


if __name__ == "__main__":
    unittest.main()

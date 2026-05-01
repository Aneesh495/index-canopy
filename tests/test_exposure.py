import unittest
from canopy.exposure import query, observe
from canopy.errors import AuditError


class Exposure(unittest.TestCase):
    def test_permission_order(self):
        calls = []

        def request(path, token, payload=None):
            calls.append(path)
            return {"siteUrl": "sc-domain:example.test", "permissionLevel": "siteUnverifiedUser"}

        with self.assertRaisesRegex(AuditError, "property-denied"):
            query("sc-domain:example.test", "2025-01-01", "2025-01-10", {}, "sample", request)
        self.assertEqual(calls, ["sites/sc-domain%3Aexample.test"])

    def test_gap(self):
        result = observe(
            [{"keys": ["2025-01-01"], "clicks": 0}],
            "2025-01-01",
            "2025-01-02",
            {"2025-01-02": "update"},
            "fixture",
        )
        first, second = result["days"]
        self.assertEqual(first["clicks"], 0)
        self.assertIsNone(first["impressions"])
        self.assertIsNone(second["clicks"])
        self.assertFalse(second["observed"])
        self.assertEqual(second["deployment"], "update")
        self.assertIsNone(result["seasonality"])

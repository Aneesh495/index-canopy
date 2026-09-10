import unittest
from canopy.exposure import query, observe, verify_exposure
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
            "synthetic",
        )
        first, second = result["days"]
        self.assertEqual(first["clicks"], 0)
        self.assertIsNone(first["impressions"])
        self.assertIsNone(second["clicks"])
        self.assertFalse(second["observed"])
        self.assertEqual(second["deployment"], "update")
        self.assertIsNone(result["seasonality"])
        verify_exposure(result)
        result["days"][1]["clicks"] = 0
        self.assertRaises(AuditError, verify_exposure, result)

    def test_bad_dates(self):
        for key in (None, "2026-01", "20260101", "2026-01-01T00:00:00Z"):
            self.assertRaises(
                AuditError,
                observe,
                [{"keys": [key]}],
                "2026-01-01",
                "2026-01-31",
                {},
                "operator-import",
            )

    def test_weekday_spread(self):
        from datetime import date, timedelta

        start = date(2026, 1, 5)
        rows = [
            {"keys": [(start + timedelta(days=i)).isoformat()], "clicks": i // 7} for i in range(56)
        ]
        result = observe(rows, "2026-01-05", "2026-03-01", {}, "operator-import")
        self.assertEqual(
            result["seasonality"][0],
            {"weekday": 0, "observations": 8, "q1": 1.75, "median": 3.5, "q3": 5.25},
        )
        self.assertIsNone(
            observe(rows[:-1], "2026-01-05", "2026-03-01", {}, "operator-import")["seasonality"]
        )

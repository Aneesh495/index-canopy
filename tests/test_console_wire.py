"""Exercise the real HTTP request builder without issuing a network request."""

import unittest
from unittest.mock import patch
from io import BytesIO
from json import loads
from canopy.exposure import query
from canopy.errors import AuditError


class ConsoleWire(unittest.TestCase):
    def test_verified_property(self):
        calls = []

        class Transport:
            def open(self, request, timeout):
                calls.append((request.get_method(), request.full_url, request.data))
                self_auth = request.get_header("Authorization")
                if self_auth != "Bearer sample":
                    raise AssertionError("credential missing")
                if request.data is None:
                    return BytesIO(
                        b'{"siteUrl":"https://example.test/","permissionLevel":"siteOwner"}'
                    )
                return BytesIO(b'{"rows":[{"keys":["2026-03-02"],"clicks":0}]}')

        with patch("canopy.exposure.build_opener", return_value=Transport()):
            result = query("https://example.test/", "2026-03-01", "2026-03-03", {}, "sample")
        self.assertEqual([r[0] for r in calls], ["GET", "POST"])
        self.assertEqual(
            calls[0][1],
            "https://www.googleapis.com/webmasters/v3/sites/https%3A%2F%2Fexample.test%2F",
        )
        self.assertEqual(calls[1][1], calls[0][1] + "/searchAnalytics/query")
        self.assertEqual(
            loads(calls[1][2]),
            {
                "dimensions": ["date"],
                "startDate": "2026-03-01",
                "endDate": "2026-03-03",
                "dataState": "final",
                "rowLimit": 1000,
            },
        )
        self.assertEqual([d["clicks"] for d in result["days"]], [None, 0, None])

    def test_reject_wrong_property(self):
        calls = []

        def service(path, *_):
            calls.append(path)
            return {"siteUrl": "sc-domain:other.test", "permissionLevel": "siteOwner"}

        with self.assertRaisesRegex(AuditError, "property-denied"):
            query("sc-domain:example.test", "2026-03-01", "2026-03-03", {}, "sample", service)
        self.assertEqual(len(calls), 1)

    def test_invalid_window_prevents_lookup(self):
        with patch("canopy.exposure.build_opener") as service:
            with self.assertRaisesRegex(AuditError, "invalid-interval"):
                query("sc-domain:example.test", "2026-03-31", "2026-03-01", {}, "sample")
            service.assert_not_called()

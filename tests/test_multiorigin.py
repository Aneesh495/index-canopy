"""Exercise per-origin exhaustion and redirects through independent servers."""

import unittest
from canopy.audit import audit
from canopy.site import site, config
from canopy.verify import verify_audit


def fixture(base):
    return {
        "/robots.txt": ("text/plain", "User-agent: *\nDisallow: /restricted/"),
        "/": ("text/html", '<a href="/further">Next</a>'),
        "/further": ("text/html", "Next"),
    }


class MultiOrigin(unittest.TestCase):
    def test_independent_budgets(self):
        with site(fixture) as (a, table, log_a), site(fixture) as (b, _, log_b):
            table["/"] = ("redirect", b + "/restricted/entry")
            record = audit(
                config(a, origins=[a, b], seeds=[a + "/", b + "/"], requests=4, render=False)
            )
            verify_audit(record)
            self.assertEqual(log_a, ["/robots.txt", "/sitemap.xml", "/"])
            self.assertEqual(log_b, ["/robots.txt", "/sitemap.xml", "/", "/further"])
            self.assertEqual(record["snapshot"]["budget"][a]["requests"], 3)
            self.assertEqual(record["snapshot"]["budget"][b]["requests"], 4)
            self.assertEqual(record["snapshot"]["budget"][b]["denied"], 1)
            self.assertEqual(record["snapshot"]["trace"][6]["reason"], "robots")

    def test_redirect_rechecked(self):
        with site(fixture) as (a, table, log_a), site(fixture) as (b, _, log_b):
            table["/"] = ("redirect", b + "/")
            record = audit(config(a, render=False))
            verify_audit(record)
            self.assertEqual(log_a, ["/robots.txt", "/sitemap.xml", "/"])
            self.assertEqual(log_b, [])
            self.assertEqual(record["snapshot"]["trace"][-1]["reason"], "scope")

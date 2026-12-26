import unittest
from datetime import timedelta

from canopy.http import Response
from canopy.policy import Policy, now
from canopy.session import Session

SITE = "https://example.test"


def config(**kwargs):
    return {
        "version": 1,
        "origins": [SITE],
        "seeds": [SITE],
        "start": (now() - timedelta(minutes=1)).isoformat(),
        "end": (now() + timedelta(hours=1)).isoformat(),
        "delay_ms": 0,
        **kwargs,
    }


class SessionTests(unittest.TestCase):
    def test_revalidate_and_opt_out(self):
        calls = []

        def fetch(url, timeout, limit, headers):
            calls.append(url)
            if url.endswith("robots.txt"):
                return Response(200, {}, b"User-agent: *\nDisallow: /private")
            if headers:
                return Response(304, {}, b"")
            return Response(200, {"etag": '"one"'}, b"visible")

        session = Session(Policy.parse(config()), transport=fetch)
        session.load_rules(SITE)
        self.assertIsNone(session.request(SITE + "/private", "page"))
        self.assertIsNone(session.request("https://other.test/", "page"))
        for _ in range(2):
            self.assertEqual(session.request(SITE + "/", "page").body, b"visible")
        self.assertEqual(calls, [SITE + "/robots.txt", SITE + "/", SITE + "/"])
        self.assertEqual(session.budget.report()[SITE]["cache_hits"], 1)

    def test_closed_on_server_error(self):
        session = Session(Policy.parse(config()), transport=lambda *_: Response(503, {}, b""))
        session.load_rules(SITE)
        self.assertIsNone(session.request(SITE + "/", "page"))
        self.assertEqual(session.budget.report()[SITE]["requests"], 2)

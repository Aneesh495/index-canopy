import unittest
from canopy.robots import parse
from canopy.errors import AuditError
from canopy.urls import normalize, public


class Robots(unittest.TestCase):
    def test_groups(self):
        policy = parse(b"""Disallow: /
User-agent: *
Disallow: /
User-agent: other
User-agent: iNDEXcanopy
Disallow: /docs/
Sitemap: https://x.test/map
Allow: /docs/open
User-agent: IndexCanopy
Disallow: /docs/open
Disallow: /*.pdf$
Disallow: /a%2Fb
Disallow: /%7Euser
Disallow: /cafe/*/draft$
""")
        for path, expected in {
            "/": True,
            "/docs/closed": False,
            "/docs/open": True,
            "/docs/Open": False,
            "/abc.pdf": False,
            "/abc.pdf?x": True,
            "/a/b": True,
            "/a%2fb": False,
            "/~user": False,
            "/cafe/a/b/draft": False,
            "/cafe/a/draft/": True,
        }.items():
            with self.subTest(path=path):
                self.assertEqual(policy.decide(normalize("https://x.test" + path))[0], expected)
        self.assertEqual(policy.maps, ("https://x.test/map",))

    def test_urls(self):
        self.assertEqual(normalize("HTTP://X.test:80/é#foo"), "http://x.test/%C3%A9")
        for raw in ("file:///a", "https://user:pass@host/", "http://host/%2e%2e", "http://x:0"):
            self.assertRaises(AuditError, normalize, raw)
        self.assertNotIn("secret", public("https://x.test/?token=secret"))

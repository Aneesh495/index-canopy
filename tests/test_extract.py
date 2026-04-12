import unittest
from canopy.extract import extract


class Extract(unittest.TestCase):
    def test_layers(self):
        doc = b"""<html lang="en"><head><base href="/docs/"><link rel="canonical" href="a">
        <meta name="robots" content="nofollow"><script type="application/ld+json">
        {"@type":"Article"}</script></head><body><img><a href="b">B</a></body></html>"""
        view = extract(
            doc, "https://x.test/", {"x-robots-tag": "noindex", "link": "</b>; rel=canonical"}
        )
        self.assertEqual(view["flags"], ["nofollow", "noindex"])
        self.assertEqual(view["edges"]["canonical"], ["https://x.test/b", "https://x.test/docs/a"])
        self.assertIn("article-headline", view["errors"])
        self.assertIn("missing-alt", view["checks"])

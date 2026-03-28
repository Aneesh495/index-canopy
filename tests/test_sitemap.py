import unittest
from canopy.sitemap import NS, parse
from canopy.errors import AuditError


class Sitemap(unittest.TestCase):
    def test_locations(self):
        xml = f"""<urlset xmlns="{NS[1:-1]}">
        <url><loc>https://x.test/a?a=1&amp;b=2</loc><lastmod>2024-01-01</lastmod></url>
        <url><loc>https://x.test/b</loc><lastmod>2024-02-31</lastmod></url>
        <url><loc>https://not-x.test/</loc></url></urlset>"""
        index, entries, problems = parse(xml.encode(), "https://x.test/map")
        self.assertFalse(index)
        self.assertEqual(entries, [("https://x.test/a?a=1&b=2", "2024-01-01")])
        self.assertEqual([p["code"] for p in problems], ["invalid-lastmod", "sitemap-origin"])

    def test_invalid(self):
        for body in (b"<!DOCTYPE x><x/>", b"<urlset/>", b"not xml"):
            self.assertRaises(AuditError, parse, body, "https://x.test/")

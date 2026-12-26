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

    def test_metadata_validation(self):
        items = (
            "<priority>2</priority>",
            "<changefreq>soon</changefreq>",
            "<lastmod>2024-05-01T00:00</lastmod>",
            "<lastmod>2024-05-01T00:00:00Z</lastmod>",
        )
        xml = (
            f'<urlset xmlns="{NS[1:-1]}">'
            + "".join("<url><loc>https://x.test/a</loc>" + item + "</url>" for item in items)
            + "</urlset>"
        )
        _, entries, errors = parse(xml.encode(), "https://x.test/map")
        self.assertEqual(
            [item["code"] for item in errors],
            ["invalid-priority", "invalid-changefreq", "invalid-lastmod"],
        )
        self.assertEqual(len(entries), 1)

    def test_compressed_map(self):
        import gzip

        body = (
            f'<urlset xmlns="{NS[1:-1]}"><url><loc>https://x.test/a</loc></url></urlset>'.encode()
        )
        self.assertEqual(
            parse(gzip.compress(body), "https://x.test/map.xml.gz"),
            parse(body, "https://x.test/map.xml"),
        )
        self.assertRaises(AuditError, parse, gzip.compress(b" " * 4_194_305), "https://x.test/map")
        self.assertRaises(AuditError, parse, b"\x1f\x8b", "https://x.test/map")

    def test_invalid(self):
        for body in (b"<!DOCTYPE x><x/>", b"<urlset/>", b"not xml"):
            self.assertRaises(AuditError, parse, body, "https://x.test/")

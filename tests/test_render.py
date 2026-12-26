import unittest
from canopy.render import Renderer
from canopy.extract import extract
from canopy.http import Response
from canopy.session import Session
from canopy.policy import Policy
from test_session import config, SITE


class Browser(unittest.TestCase):
    def test_cross_origin_assets(self):
        from canopy.site import site, config as fixture_config
        from canopy.audit import audit
        from canopy.verify import verify_audit

        body = '<script src="https://outside.test/a.js"></script><link rel="stylesheet" href="https://outside.test/a.css">'
        with site(lambda _: {"/": ("text/html", body)}) as (base, _, log):
            record = audit(fixture_config(base))
            verify_audit(record)
            self.assertEqual(log, ["/robots.txt", "/sitemap.xml", "/"])
            denials = [
                t for t in record["snapshot"]["trace"] if t.get("reason") == "cross-origin-resource"
            ]
            self.assertEqual(len(denials), 2)

    def test_isolated(self):
        html = b"""<body><script>
        document.body.innerHTML += '<a href="/lazy">Next</a>';
        fetch('https://external.test/').catch(()=>{});
        throw Error('fixture');
        </script></body>"""
        response = Response(200, {"content-type": "text/html"}, html)
        session = Session(Policy.parse(config(render=True)))
        with Renderer() as browser:
            view, metrics = browser.capture(
                session, SITE + "/", response, extract(html, SITE + "/", {})
            )
        self.assertEqual(view["edges"]["link"], [SITE + "/lazy"])
        self.assertEqual(metrics["script_errors"], 1)
        self.assertGreater(metrics["blocked_resources"], 0)
        self.assertEqual(metrics["blocked_by_type"]["fetch"], 1)
        self.assertEqual(session.trace, [])

import unittest
from canopy.render import Renderer
from canopy.extract import extract
from canopy.http import Response
from canopy.session import Session
from canopy.policy import Policy
from test_session import config, SITE


class Browser(unittest.TestCase):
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
        self.assertEqual(session.trace, [])

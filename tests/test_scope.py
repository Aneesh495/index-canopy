import unittest
from canopy.policy import Policy
from canopy.session import Session
from canopy.errors import AuditError
from canopy.http import Response
from test_session import SITE, config


class SharedOrigin(unittest.TestCase):
    def test_directory_only(self):
        calls = []

        def transport(url, *_):
            calls.append(url)
            return Response(404, {}, b"")

        policy = Policy.parse(config(seeds=[SITE + "/project/"], include=[SITE + "/project/"]))
        subject = Session(policy, transport=transport)
        subject.load_rules(SITE)
        for kind, path in [
            ("page", "/project-other/"),
            ("script", "/other.js"),
            ("sitemap", "/sitemap.xml"),
            ("robots", "/other/robots.txt"),
        ]:
            self.assertIsNone(subject.request(SITE + path, kind))
            self.assertEqual(subject.trace[-1]["reason"], "path-scope")
        subject.request(SITE + "/project/index.html", "page")
        self.assertEqual(calls, [SITE + "/robots.txt", SITE + "/project/index.html"])

    def test_seed_validation(self):
        self.assertRaises(AuditError, Policy.parse, config(include=[SITE + "/project/"]))
        self.assertRaises(AuditError, Policy.parse, config(include=[SITE + "/project"]))

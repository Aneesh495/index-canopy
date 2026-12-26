from datetime import timedelta
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from canopy.errors import AuditError
from canopy.policy import Policy, now
from canopy.records import read, save
from canopy.session import Session
from canopy.http import Response
from canopy.urls import public
from test_session import config, SITE


class Limits(unittest.TestCase):
    def test_invalid_inputs(self):
        for args in (
            {"version": True},
            {"start": "2025-01-01"},
            {"requests": False},
            {"retries": 4},
            {"end": (now() - timedelta(seconds=1)).isoformat()},
            {"origins": [SITE, SITE]},
            {"seeds": ["https://outside.invalid"]},
            {"foo": 0},
            {"exclude": ["https://other.test/"]},
        ):
            with self.subTest(args=args):
                self.assertRaises(AuditError, Policy.parse, config(**args))

    def test_explicit_exclusion(self):
        policy = Policy.parse(config(exclude=[SITE + "/internal/"]))
        session = Session(policy, transport=lambda *_: Response(404, {}, b""))
        session.load_rules(SITE)
        self.assertIsNone(session.request(SITE + "/internal/x", "page"))
        self.assertEqual(session.trace[-1]["reason"], "excluded")
        self.assertEqual(session.budget.report()[SITE]["requests"], 1)

    def test_secret_paths(self):
        self.assertNotIn("secret-123", public(SITE + "/token/secret-123?key=secret-123"))

    def test_duplicate_write(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "audit.json"

            def write(i):
                try:
                    save(out, {"id": i})
                    return i
                except AuditError as exc:
                    self.assertEqual(exc.code, "output-exists")

            with ThreadPoolExecutor(4) as pool:
                results = [n for n in pool.map(write, range(8)) if n is not None]
            self.assertEqual(results, [read(out)["id"]])
            self.assertEqual(list(Path(tmp).iterdir()), [out])
            self.assertRaises(AuditError, save, out, {})
            out.write_text('{"version":1,"version":2}')
            self.assertRaises(AuditError, read, out)

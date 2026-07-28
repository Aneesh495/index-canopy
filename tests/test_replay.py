import unittest
from canopy.site import config, site, routes, V0
from canopy.audit import audit
from canopy.errors import AuditError
from canopy.change import replay, predict, verify_plan
from canopy.verify import verify_audit


class Replay(unittest.TestCase):
    def setUp(self):
        with site(lambda base: routes(base, V0)) as (self.base, _, _):
            self.record = audit(config(self.base, render=False))

    def test_duplicate_operation(self):
        edit = {"url": self.base + "/guide", "op": "canonical", "value": self.base + "/guide"}
        self.assertRaises(AuditError, predict, self.record, [edit, edit])
        verify_audit(self.record)

    def test_scope(self):
        with site(lambda base: routes(base, V0)) as (base, _, _):
            other = audit(config(base, render=False))
        self.assertRaises(AuditError, replay, self.record, other)

    def test_edits(self):
        edits = [
            {"url": self.base + "/retired", "op": "noindex", "value": False},
            {"url": self.base + "/", "op": "link", "value": self.base + "/leaf"},
            {"url": self.base + "/archive", "op": "remove-sitemap", "value": None},
        ]
        predict_result = predict(self.record, edits)
        self.assertEqual(
            predict_result["delta"]["eligible_after"], self.record["report"]["eligible"] + 2
        )
        verify_plan(self.record, predict_result)
        predict_result["patches"][0]["trace"] = 0
        self.assertRaises(AuditError, verify_plan, self.record, predict_result)
        verify_audit(self.record)

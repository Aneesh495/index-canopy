import unittest
from canopy.errors import AuditError
from canopy.preview import sitemap_patch
from canopy.site import site, config, routes, V0
from canopy.audit import audit
from canopy.change import predict
from canopy.verify import verify_audit


class Preview(unittest.TestCase):
    def test_preview(self):
        with site(lambda base: routes(base, V0)) as (base, table, _):
            record = audit(config(base, render=False))
            verify_audit(record)
            content = table["/sitemap.xml"][1].encode()
        source = base + "/sitemap.xml"
        patch = sitemap_patch(record, source, content, [base + "/retired"])
        self.assertIn("retired", "\n".join(patch["diff"]))
        self.assertRaises(
            AuditError, sitemap_patch, record, source, content + b" ", [base + "/retired"]
        )
        simulation = predict(
            record, [{"url": base + "/guide", "op": "canonical", "value": base + "/guide"}]
        )
        self.assertEqual(simulation["delta"]["eligible_after"], record["report"]["eligible"] + 1)
        verify_audit(record)

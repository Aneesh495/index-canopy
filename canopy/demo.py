"""Re-crawl each local deployment and compare predicted and measured outcomes."""

from .audit import audit
from .change import replay, predict
from .site import site, routes, VERSIONS, config
from .urls import target, digest
from .errors import AuditError


def demo():
    versions, transitions = [], []
    with site(lambda base: routes(base, VERSIONS[0])) as (base, table, requests):
        policy = config(base)
        edits = [
            [{"url": base + "/bounce", "op": "redirect", "value": base + "/leaf"}],
            [{"url": base + "/guide", "op": "canonical", "value": base + "/guide"}],
        ]
        for index, metadata in enumerate(VERSIONS):
            table.clear()
            table.update(routes(base, metadata))
            deployment_inputs = {
                p: {"kind": kind, "hash": digest(body.encode())}
                for p, (kind, body) in table.items()
            }
            requests.clear()
            record = audit(policy)
            observed = [
                target(t["url"]) for t in record["snapshot"]["trace"] if t["action"] == "sent"
            ]
            if observed != requests or "/hidden" in requests:
                raise AuditError("request-mismatch")
            versions.append(
                {
                    "deployment": "v" + str(index),
                    "metadata": metadata,
                    "deployment_inputs": deployment_inputs,
                    "server_log": list(requests),
                    "audit": record,
                }
            )
            if index:
                before = versions[index - 1]["audit"]
                prediction = predict(before, edits[index - 1])
                measured = replay(before, record)
                transitions.append({"predicted": prediction, "observed": measured})
    return {"version": 1, "kind": "fixture", "versions": versions, "transitions": transitions}

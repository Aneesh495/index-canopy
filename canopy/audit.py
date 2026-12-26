from .analysis import evaluate
from .crawl import Crawl
from .policy import Policy
from .records import fingerprint
from .render import Renderer


def audit(config, cache=None):
    policy = Policy.parse(config)
    if policy.render:
        with Renderer() as renderer:
            raw = Crawl(policy, cache, renderer).run()
    else:
        raw = Crawl(policy, cache).run()
    report = evaluate(raw)
    return {
        "version": 1,
        "snapshot": raw,
        "report": report,
        "snapshot_hash": fingerprint(raw),
        "report_hash": fingerprint(report),
    }

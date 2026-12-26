"""Acceptance workload with a server-side oracle independent of crawler rules."""

from time import monotonic
from .audit import audit
from .site import site, config
from .urls import target, public, digest
from .verify import require, verify_audit
from .errors import AuditError
from .exposure import query

COUNT = 3000
MAP = '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
POLICIES = [
    """User-agent: *
Disallow: /
User-agent: Other
Disallow: /public/
User-agent: IndexCanopy
Disallow: /hidden/
Sitemap: {base}/sitemap.xml
User-agent: indexcanopy
Allow: /hidden/allowed/
Disallow: /*.pdf$
""",
    """User-agent: *
Disallow: /public/
Disallow: /hidden/allowed/
Allow: /public/1$
Sitemap: {base}/sitemap.xml
""",
]


def paths():
    for i in range(COUNT):
        prefix = ("public/", "hidden/", "hidden/allowed/")[i % 3]
        yield "/" + prefix + str(i)
    yield from ("/paper.pdf", "/away", "/retry", "/private?token=fixture-secret-value")


def expected(path, version):
    if version == 0:
        return (
            not path.startswith("/hidden/") or path.startswith("/hidden/allowed/")
        ) and path != "/paper.pdf"
    return not path.startswith(("/public/", "/hidden/allowed/")) or path == "/public/1"


def fixture(base):
    table = {
        "/robots.txt": ("text/plain", POLICIES[0].format(base=base)),
        "/sitemap.xml": (
            "application/xml",
            MAP + "".join(f"<url><loc>{base}{path}</loc></url>" for path in paths()) + "</urlset>",
        ),
        "/": ("text/html", "<html lang=en><title>Start</title><body>Home</body></html>"),
        "/away": ("redirect", "http://outside.invalid/stop"),
    }
    for path in paths():
        if path != "/away":
            table[path] = (
                "text/html",
                f"<html lang=en><title>Item</title><body>{path}</body></html>",
            )
    return table


def workload():
    runs = []
    with site(fixture) as (base, table, log):
        options = config(base, requests=3200, render=False, duration=300)
        cache = {}
        for version in range(2):
            table["/robots.txt"] = ("text/plain", POLICIES[version].format(base=base))
            table["/retry"] = ("retry", table["/retry"][1])
            log.clear()
            start = monotonic()
            record = audit(options, cache)
            seconds = round(monotonic() - start, 4)
            # The fixture contains a secret canary. Never persist the raw server path.
            runs.append(
                {
                    "audit": record,
                    "log": [target(public(base + path)) for path in log],
                    "elapsed_s": seconds,
                    "policy": version,
                }
            )
    check_workload(runs)
    return runs


def check_workload(runs):
    require(len(runs) == 2, "workload-count")
    for version, run in enumerate(runs):
        require(run["policy"] == version, "policy-version")
        record = run["audit"]
        verify_audit(record)
        raw = record["snapshot"]
        base = raw["origins"][0]
        log = run["log"]
        require(
            raw["trace"][0]["sha256"] == digest(POLICIES[version].format(base=base).encode()),
            "robots-input",
        )
        require(
            raw["trace"][1]["sha256"] == digest(fixture(base)["/sitemap.xml"][1].encode()),
            "map-input",
        )
        for event in raw["trace"]:
            if event["kind"] != "page" or event.get("reason") == "scope":
                continue
            path = target(event["url"])
            if version == 0:
                expected_line = (
                    9
                    if path.startswith("/hidden/allowed/")
                    else 6
                    if path.startswith("/hidden/")
                    else 10
                    if path == "/paper.pdf"
                    else 0
                )
            else:
                expected_line = (
                    4
                    if path == "/public/1"
                    else 2
                    if path.startswith("/public/")
                    else 3
                    if path.startswith("/hidden/allowed/")
                    else 0
                )
            require(event["line"] == expected_line, "rule-line")
        expected_log = ["/robots.txt", "/sitemap.xml", "/"]
        denied = set()
        for path in paths():
            key = target(public(base + path))
            if expected(path, version):
                expected_log.append(key)
                if path == "/retry":
                    expected_log.append(key)
            else:
                denied.add(key)
        require(expected_log == log, "oracle-log")
        sent = [target(t["url"]) for t in raw["trace"] if t["action"] == "sent"]
        require(log == sent, "server-log")
        require(
            denied == {target(t["url"]) for t in raw["trace"] if t.get("reason") == "robots"},
            "oracle-denials",
        )
        require(
            any(
                t.get("reason") == "scope" and t["url"] == "http://outside.invalid/stop"
                for t in raw["trace"]
            ),
            "scope-denial",
        )
        meter = raw["budget"][base]
        require(
            meter["retry_count"] == 1 and (version == 0 or meter["cache_hits"] > 0), "retry-cache"
        )
        require("fixture-secret-value" not in str(run), "redaction")


def console_fixture():
    calls = []

    def transport(path, token, body=None):
        calls.append(path)
        if body is None:
            return {"siteUrl": "sc-domain:fixture.test", "permissionLevel": "siteFullUser"}
        return {
            "rows": [
                {"keys": ["2025-04-01"], "clicks": 0, "impressions": 18},
                {"keys": ["2025-04-03"], "clicks": 4, "impressions": 40},
            ]
        }

    result = query(
        "sc-domain:fixture.test",
        "2025-04-01",
        "2025-04-04",
        {"2025-04-03": "v2"},
        "fixture-token",
        transport,
    )
    result["source"] = "synthetic"
    require(result["days"][1]["clicks"] is None and result["days"][0]["clicks"] == 0, "gap")
    require(
        calls
        == [
            "sites/sc-domain%3Afixture.test",
            "sites/sc-domain%3Afixture.test/searchAnalytics/query",
        ],
        "permission-order",
    )
    return result


def negative_controls(demo):
    from copy import deepcopy
    from .records import fingerprint
    from .verify import verify_audit

    controls = {}
    for mutation in (
        "suggestion",
        "denial",
        "coverage",
        "body",
        "meter",
        "timestamp",
        "render-diff",
        "query-leak",
        "unknown-directive",
        "out-of-scope",
    ):
        bad = deepcopy(demo["versions"][0]["audit"])
        raw, report = bad["snapshot"], bad["report"]
        if mutation == "suggestion":
            report["issues"][0]["trace"] = [0]
        elif mutation == "denial":
            event = next(t for t in raw["trace"] if t.get("reason") == "robots")
            event.update(action="sent", size=0, status=200, attempt=0, error=None)
        elif mutation == "coverage":
            report["indexed_pages"] = 7
        elif mutation == "body":
            raw["pages"][raw["seeds"][0]]["static"]["dom_hash"] = "0" * 64
        elif mutation == "meter":
            raw["budget"][raw["origins"][0]]["requests"] -= 1
        elif mutation == "render-diff":
            raw["pages"][raw["seeds"][0]]["dom_diff"]["changed_elements"] += 100
        elif mutation == "query-leak":
            raw["pages"][raw["seeds"][0]]["static"]["edges"]["link"].append(
                raw["seeds"][0] + "zz?secret=fixture"
            )
        elif mutation == "unknown-directive":
            raw["pages"][raw["seeds"][0]]["static"]["meta"].append("noindex")
        elif mutation == "out-of-scope":
            raw["trace"][1]["url"] = "https://outside.invalid/sitemap.xml"
        else:
            raw["started"] = raw["finished"] = "2000-01-01T00:00:00+00:00"
        bad.update(snapshot_hash=fingerprint(raw), report_hash=fingerprint(report))
        try:
            verify_audit(bad, max_age=7)
        except AuditError as exc:
            controls[mutation] = exc.code
        else:
            raise AuditError("negative-control-accepted")
    return controls

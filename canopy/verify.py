"""Replay decision invariants independently of the producer's report hashes."""

from collections import Counter
from datetime import timedelta
from .analysis import evaluate
from .difference import compare_dom
from .contracts import valid_url, validate_shape
from .change import predict, replay
from .errors import AuditError
from .policy import now, timestamp
from .records import fingerprint
from .urls import origin, target


def require(condition, code):
    if not condition:
        raise AuditError(code)


def validate_trace(raw):
    trace = raw["trace"]
    sites = set(raw["origins"])
    require(sites == set(raw["budget"]) == set(raw["robots"]), "scope-mismatch")
    totals = {site: Counter() for site in sites}
    paused = set()
    previous = None
    for number, event in enumerate(trace):
        url = event["url"]
        valid_url(url)
        require(event["id"] == number, "trace-order")
        site = origin(url)
        last = previous
        previous = event
        if event["action"] == "denied":
            require("status" not in event and "reason" in event, "denial")
            if site in sites:
                totals[site]["denied"] += 1
            else:
                cross_asset = (
                    event["kind"] in ("script", "stylesheet")
                    and event["reason"] == "cross-origin-resource"
                )
                require(event["reason"] == "scope" or cross_asset, "scope-mismatch")
            continue
        require(event["action"] == "sent" and site in sites, "unauthorized-request")
        require(
            event["kind"] in ("robots", "sitemap", "page", "script", "stylesheet"), "invalid-kind"
        )
        require(site not in paused, "request-after-pause")
        if event["status"] == 429:
            paused.add(site)
        if event["attempt"] > 0:
            require(
                last
                and last["action"] == "sent"
                and last["url"] == url
                and last["kind"] == event["kind"]
                and last["attempt"] + 1 == event["attempt"]
                and (last["status"] in (502, 503, 504) or last.get("error") == "network"),
                "retry-chain",
            )
        counter = totals[site]
        counter["requests"] += 1
        counter["body_bytes"] += event["size"]
        counter["retry_count"] += int(event["attempt"] > 0)
        counter["cache_hits"] += int(event["status"] == 304 and not event["error"])
        require(
            0 <= event["size"] <= 1048577 and 0 <= event["attempt"] <= raw["limits"]["retries"],
            "request-budget",
        )
        require(not any(url.startswith(p) for p in raw["exclusions"]), "excluded-request")
        prefixes = raw.get("inclusions", [])
        if prefixes and not (event["kind"] == "robots" and url == site + "/robots.txt"):
            require(any(url.startswith(p) for p in prefixes), "path-scope")
        robots = raw["robots"][site]
        require([r["line"] for r in robots["rules"]] == robots["lines"], "rule-provenance")
        if event["kind"] == "robots":
            require(number in robots["trace"], "untracked-robots")
        else:
            require(
                robots["status"] in ("loaded", "absent") and max(robots["trace"]) < number,
                "missing-robots",
            )
            require(
                event["line"] == 0
                or any(rule["allow"] and rule["line"] == event["line"] for rule in robots["rules"]),
                "rule-provenance",
            )
    for site, budget in raw["budget"].items():
        require(
            dict(budget)
            == {
                name: totals[site][name]
                for name in ("requests", "body_bytes", "retry_count", "cache_hits", "denied")
            },
            "meter-mismatch",
        )
        require(
            budget["requests"] <= raw["limits"]["requests"]
            and budget["body_bytes"] <= raw["limits"]["bytes_per_origin"],
            "budget-exceeded",
        )
    for source in raw["sitemaps"]:
        event = trace[source["trace"]]
        require(event["url"] == source["url"] and event["kind"] == "sitemap", "sitemap-provenance")
        if source["state"] in ("urlset", "index"):
            require(event["status"] in (200, 304) and not event["error"], "sitemap-status")
    for url, page in raw["pages"].items():
        require(origin(url) in sites, "page-scope")
        event = trace[page["trace"]]
        require(event["kind"] == "page" and event["url"] == url, "page-provenance")
        expected = None if event["action"] == "denied" or event.get("error") else event["status"]
        if expected == 304:
            expected = 200
        require(page["status"] == expected, "page-status")
        if "rendered" in page:
            metrics = page["experience"]
            if "blocked_by_type" in metrics:
                require(
                    sum(metrics["blocked_by_type"].values()) == metrics["blocked_resources"]
                    and all(type(n) is int and n > 0 for n in metrics["blocked_by_type"].values()),
                    "resource-count",
                )
            if "dom_diff" in page:
                require(compare_dom(page) == page["dom_diff"], "dom-difference")
            require(metrics["final_url"] == url, "render-origin")
            for script in metrics["resource_trace"]:
                require(
                    trace[script]["kind"] in ("script", "stylesheet")
                    and trace[script]["url"]
                    in page["static"].get(
                        "scripts" if trace[script]["kind"] == "script" else "styles", []
                    ),
                    "resource-provenance",
                )
        if "static" in page:
            require(page["static"]["dom_hash"] == event["sha256"], "body-mismatch")


def verify_audit(record, max_age=None):
    require(
        set(record) == {"version", "snapshot", "report", "snapshot_hash", "report_hash"}
        and record["version"] == 1,
        "audit-schema",
    )
    raw = record["snapshot"]
    require(raw["version"] == 1, "snapshot-schema")
    require(
        fingerprint(raw) == record["snapshot_hash"]
        and fingerprint(record["report"]) == record["report_hash"],
        "hash-mismatch",
    )
    started, finished = timestamp(raw["started"]), timestamp(raw["finished"])
    require(started <= finished <= now() + timedelta(minutes=1), "invalid-time")
    if max_age is not None:
        require(
            0 < max_age <= 365 and now() - finished <= timedelta(days=max_age), "stale-snapshot"
        )
    validate_shape(raw)
    validate_trace(raw)
    require(evaluate(raw) == record["report"], "report-mismatch")
    report = record["report"]
    require(
        set(report) == {"routes", "clusters", "issues", "reachable", "eligible"}, "unexpected-claim"
    )
    # Independent fixed-point closure uses only navigation, never sitemap membership.
    reachable = set(raw["seeds"]) & raw["pages"].keys()
    while True:
        new = set()
        for url in reachable:
            page = raw["pages"][url]
            view = page.get("rendered", page.get("static", {}))
            if "redirect" in page:
                new.add(page["redirect"])
            elif "nofollow" not in view.get("flags", []):
                new.update(view.get("edges", {}).get("link", []))
        new.intersection_update(raw["pages"])
        if new <= reachable:
            break
        reachable.update(new)
    eligible = set()
    for url in reachable:
        page = raw["pages"][url]
        view = page.get("rendered", page.get("static"))
        if (
            view
            and page["status"] == 200
            and "noindex" not in view["flags"]
            and not page.get("render_error")
            and set(view["edges"].get("canonical", [])) <= {url}
        ):
            eligible.add(url)
    require(
        report["eligible"] == len(eligible)
        and report["reachable"] == len(reachable)
        and {u for u, row in report["routes"].items() if row["eligible"]} == eligible,
        "independent-eligibility",
    )
    return eligible


def verify_demo(data):
    require(
        data["version"] == 1
        and data["kind"] == "fixture"
        and len(data["versions"]) == 3
        and len(data["transitions"]) == 2,
        "demo-schema",
    )
    expected = [{"/", "/spa"}, {"/", "/spa", "/leaf"}, {"/", "/spa", "/leaf", "/guide"}]
    for number, item in enumerate(data["versions"]):
        audit = item["audit"]
        raw = audit["snapshot"]
        require(
            {target(url) for url in verify_audit(audit)} == expected[number], "fixture-eligibility"
        )
        if "deployment_inputs" in item:
            from .site import routes, VERSIONS
            from .urls import digest

            reference = routes(raw["origins"][0], VERSIONS[number])
            inputs = {
                p: {"kind": kind, "hash": digest(body.encode())}
                for p, (kind, body) in reference.items()
            }
            require(
                item["deployment_inputs"] == inputs and item["metadata"] == VERSIONS[number],
                "deployment-input",
            )
            for path, (kind, body) in reference.items():
                page = raw["pages"].get(raw["origins"][0] + path)
                if page and kind == "text/html":
                    require(page["static"]["dom_hash"] == inputs[path]["hash"], "fixture-html")
                if page and kind == "redirect":
                    require(page["redirect"] == raw["origins"][0] + body, "fixture-redirect")
        sent = [target(t["url"]) for t in raw["trace"] if t["action"] == "sent"]
        require(sent == item["server_log"] and "/hidden" not in sent, "server-log")
        require(
            any(
                target(t["url"]) == "/hidden" and t.get("reason") == "robots" for t in raw["trace"]
            ),
            "missing-denial",
        )
        base = raw["origins"][0]
        home = raw["pages"][base + "/"]
        spa = raw["pages"][base + "/spa"]
        require(
            base + "/spa" not in home["static"]["edges"]["link"]
            and base + "/spa" in home["rendered"]["edges"]["link"],
            "hidden-client-route",
        )
        require(
            "canonical" not in spa["static"]["edges"]
            and spa["rendered"]["edges"]["canonical"] == [base + "/spa"],
            "client-canonical",
        )
        require("noindex" in raw["pages"][base + "/retired"]["static"]["flags"], "missing-noindex")
        rules = {issue["rule"] for issue in audit["report"]["issues"]}
        needed = {
            "canonical-loop",
            "render-tags",
            "render-links",
            "script-error",
            "sitemap-conflict",
            "noindex",
            "duplicate-split",
            "pagination",
            "stale-lastmod",
            "schema",
            "accessibility",
        }
        require(
            needed <= rules
            and ("redirect-loop" in rules) == (number == 0)
            and ("canonical-conflict" in rules) == (number < 2),
            "fixture-diagnostics",
        )
        if number:
            before = data["versions"][number - 1]["audit"]
            transition = data["transitions"][number - 1]
            measured = replay(before, audit)
            require(transition["observed"] == measured, "replay-mismatch")
            require(
                {target(u) for u in measured["eligibility_gains"]}
                == expected[number] - expected[number - 1]
                and not measured["eligibility_losses"],
                "eligibility-churn",
            )
            require(
                list(map(target, measured["changed_responses"]))
                == [["/bounce"], ["/guide"]][number - 1],
                "changed-responses",
            )
            edits = [
                {k: patch[k] for k in ("url", "op", "value")}
                for patch in transition["predicted"]["patches"]
            ]
            require(transition["predicted"] == predict(before, edits), "simulation-mismatch")
            require(
                transition["predicted"]["delta"]["eligible_after"] == len(expected[number]),
                "prediction-mismatch",
            )

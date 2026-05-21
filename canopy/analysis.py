"""Auditable lab eligibility, issue provenance and prioritization."""

from collections import Counter, defaultdict
from datetime import date
from .graph import (
    clusters,
    cycles,
    distribution,
    dominance,
    edges,
    effective,
    navigation,
    reachable,
)
from .urls import origin

RULES = {
    "redirect-loop": (5, "Replace the redirect cycle with a single final destination."),
    "canonical-loop": (5, "Point each duplicate at one terminal canonical."),
    "canonical-conflict": (5, "Keep one canonical declaration across HTTP and HTML."),
    "canonical-unavailable": (4, "Check the declared destination and its index directives."),
    "duplicate-split": (4, "Review identical text and select a preferred route."),
    "sitemap-conflict": (4, "List only the preferred, accessible routes in the sitemap."),
    "stale-lastmod": (2, "Compare the sitemap date against the response modification date."),
    "orphan": (3, "Link this route from a reachable page or remove the sitemap entry."),
    "noindex": (3, "Review the exclusion against the intended publication state."),
    "pagination": (2, "Review missing reciprocal pagination or a self-reference."),
    "alternate": (2, "Review the return language link."),
    "render-links": (2, "Check the navigation revealed after script execution."),
    "render-tags": (3, "Reconcile static and rendered metadata."),
    "script-error": (3, "Check script failures in the isolated replay."),
    "schema": (2, "Review structured data syntax and required properties."),
    "accessibility": (2, "Review the failed HTML accessibility checks."),
    "mobile-overflow": (1, "Inspect overflow at the lab viewport width."),
    "incomplete": (4, "Check crawl limits, response status and render coverage."),
}


def eligibility(url, page, distance):
    view = effective(page)
    reasons = []
    if url not in distance:
        reasons.append("unreachable")
    if page["status"] != 200 or not view:
        reasons.append("no-html")
    if "noindex" in view.get("flags", []):
        reasons.append("noindex")
    if any(dest != url for dest in edges(page, "canonical")):
        reasons.append("other-canonical")
    if page.get("render_error"):
        reasons.append("unknown-render")
    return reasons


def evaluate(snapshot):
    pages = snapshot["pages"]
    graph = navigation(pages)
    distance = reachable(graph, snapshot["seeds"])
    mass = distribution(graph)
    parents = dominance(graph, snapshot["seeds"])
    incoming = Counter(v for links in graph.values() for v in links)
    rows = {}
    issues = []
    duplicates = defaultdict(list)

    def issue(kind, urls):
        weight, action = RULES[kind]
        members = sorted(set(urls))
        traces = sorted({pages[u]["trace"] for u in members if u in pages})
        for u in members:
            traces.extend(pages.get(u, {}).get("experience", {}).get("resource_trace", []))
            for loc in snapshot["locations"].get(u, []):
                traces.extend(m["trace"] for m in snapshot["sitemaps"] if m["url"] == loc["map"])
        issues.append(
            {
                "rule": kind,
                "urls": members,
                "trace": sorted(set(traces)),
                "priority": weight * 100 + round(100 * sum(mass.get(u, 0) for u in members)),
                "action": action,
            }
        )

    for url, page in pages.items():
        view = effective(page)
        reasons = eligibility(url, page, distance)
        rows[url] = {
            "depth": distance.get(url),
            "incoming": incoming[url],
            "mass": mass[url],
            "dominator": parents.get(url),
            "eligible": not reasons,
            "reasons": reasons,
        }
        canon = edges(page, "canonical")
        if len(canon) > 1:
            issue("canonical-conflict", [url])
        for dest in canon:
            if origin(dest) in snapshot["origins"] and (
                dest not in pages
                or not effective(pages[dest])
                or "noindex" in effective(pages[dest])["flags"]
            ):
                issue("canonical-unavailable", [url, dest])
        if not view or page.get("render_error"):
            if not page.get("redirect"):
                issue("incomplete", [url])
        if view.get("text_hash"):
            duplicates[view["text_hash"]].append(url)
        if "noindex" in reasons:
            issue("noindex", [url])
        if url in snapshot["locations"]:
            if any(r != "unreachable" for r in reasons):
                issue("sitemap-conflict", [url])
            if "unreachable" in reasons and view:
                issue("orphan", [url])
            if page.get("modified") and any(
                row["lastmod"]
                and date.fromisoformat(row["lastmod"][:10])
                < date.fromisoformat(page["modified"][:10])
                for row in snapshot["locations"][url]
            ):
                issue("stale-lastmod", [url])
        for direction, reverse in (("next", "prev"), ("prev", "next")):
            for dest in edges(page, direction):
                if dest == url or (dest in pages and url not in edges(pages[dest], reverse)):
                    issue("pagination", [url, dest])
        for kind, targets in view.get("edges", {}).items():
            if kind.startswith("alternate:"):
                for dest in targets:
                    if dest in pages and not any(
                        url in vs
                        for k, vs in effective(pages[dest]).get("edges", {}).items()
                        if k.startswith("alternate:")
                    ):
                        issue("alternate", [url, dest])
        if "rendered" in page:
            static = page["static"]
            if static["edges"].get("link") != view["edges"].get("link"):
                issue("render-links", [url])
            if any(view[key] != static[key] for key in ("meta", "title_hash", "schema")) or (
                static["edges"].get("canonical") != view["edges"].get("canonical")
            ):
                issue("render-tags", [url])
            if page["experience"]["script_errors"]:
                issue("script-error", [url])
            if page["experience"]["overflow_px"]:
                issue("mobile-overflow", [url])
        if view.get("checks"):
            issue("accessibility", [url])
        if view.get("errors"):
            issue("schema", [url])
    for kind, mapping in (
        ("redirect-loop", {u: p["redirect"] for u, p in pages.items() if p.get("redirect")}),
        (
            "canonical-loop",
            {
                u: edges(p, "canonical")[0]
                for u, p in pages.items()
                if len(edges(p, "canonical")) == 1 and edges(p, "canonical")[0] != u
            },
        ),
    ):
        for group in cycles(mapping):
            issue(kind, group)
    for members in duplicates.values():
        if (
            len(members) > 1
            and len({tuple(edges(pages[u], "canonical") or [u]) for u in members}) > 1
        ):
            issue("duplicate-split", members)
    issues.sort(key=lambda i: (-i["priority"], i["rule"], i["urls"]))
    return {
        "routes": rows,
        "clusters": clusters(pages),
        "issues": issues,
        "reachable": len(distance),
        "eligible": sum(item["eligible"] for item in rows.values()),
    }

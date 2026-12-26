from datetime import timezone
from email.utils import parsedate_to_datetime

from .discovery import discover
from .difference import compare_dom
from .errors import AuditError
from .extract import extract
from .frontier import Frontier
from .policy import now
from .session import Session, REDIRECTS
from .urls import normalize, public


def last_modified(headers):
    try:
        return parsedate_to_datetime(headers["last-modified"]).astimezone(timezone.utc).isoformat()
    except ValueError, KeyError, OverflowError:
        return None


def export_view(view):
    return {
        **view,
        "edges": {k: sorted(public(v) for v in vs) for k, vs in view["edges"].items()},
        "scripts": [public(v) for v in view["scripts"]],
        "styles": [public(v) for v in view["styles"]],
    }


class Crawl:
    def __init__(self, policy, cache=None, renderer=None):
        self.policy = policy
        self.session = Session(policy, cache)
        self.frontier = Frontier(policy)
        self.renderer = renderer
        self.pages = {}
        self.rendered = 0
        self.dropped = 0
        self.edge_bytes = 0

    def offer(self, url, depth, redirects=0):
        if reason := self.frontier.offer(url, depth, redirects):
            if self.dropped < 4096:
                self.session.deny(url, "page", reason)
            self.dropped += 1

    def visit(self, url, depth, redirects):
        result = self.session.request(url, "page")
        page = {"trace": len(self.session.trace) - 1, "status": None, "depth": depth}
        self.pages[public(url)] = page
        if not result:
            return
        page["status"] = result.status
        page["modified"] = last_modified(result.headers)
        if result.status in REDIRECTS:
            try:
                dest = normalize(result.headers["location"], url)
                page["redirect"] = public(dest)
                self.offer(dest, depth, redirects + 1)
            except KeyError, AuditError:
                page["error"] = "invalid-redirect"
            return
        if result.status != 200:
            return
        if result.headers.get("content-type", "").split(";")[0].lower() not in (
            "text/html",
            "application/xhtml+xml",
        ):
            page["error"] = "non-html"
            return
        try:
            static = extract(result.body, url, result.headers)
        except AuditError as exc:
            page["error"] = exc.code
            return
        page["static"] = export_view(static)
        view = static
        if self.policy.render:
            if self.rendered >= self.policy.max_render:
                page["render_error"] = "render-limit"
            elif self.renderer:
                self.rendered += 1
                try:
                    view, metrics = self.renderer.capture(self.session, url, result, static)
                    page["rendered"] = export_view(view)
                    page["experience"] = metrics
                    page["dom_diff"] = compare_dom(page)
                except AuditError as exc:
                    page["render_error"] = exc.code
            else:
                page["render_error"] = "renderer-unavailable"
        for snapshot in (static,) if static is view else (static, view):
            self.edge_bytes += sum(
                len(url) + 32 for urls in snapshot["edges"].values() for url in urls
            )
            if self.edge_bytes > 16_000_000:
                raise AuditError("graph-limit")
            for kind, targets in snapshot["edges"].items():
                if kind != "nofollow" and (kind != "link" or "nofollow" not in snapshot["flags"]):
                    for dest in targets:
                        self.offer(dest, depth + 1)

    def run(self):
        session = self.session
        started = now()
        for site in self.policy.origins:
            session.load_rules(site)
        for url in self.policy.seeds:
            self.offer(url, 0)
        maps, locations = discover(session)
        for url in locations:
            self.offer(url, 0)
        while self.frontier:
            self.visit(*self.frontier.pop())
        return {
            "version": 1,
            "started": started.isoformat(),
            "finished": now().isoformat(),
            "origins": list(self.policy.origins),
            "exclusions": list(map(public, self.policy.exclude)),
            "inclusions": list(map(public, self.policy.include)),
            "seeds": list(map(public, self.policy.seeds)),
            "limits": {
                "requests": self.policy.requests,
                "bytes_per_origin": self.policy.bytes_per_origin,
                "duration": self.policy.duration,
                "delay_ms": self.policy.delay_ms,
                "render": self.policy.render,
                "max_render": self.policy.max_render,
                "max_depth": self.policy.max_depth,
                "retries": self.policy.retries,
            },
            "robots": session.robots,
            "sitemaps": maps,
            "trace": session.trace,
            "locations": {public(url): rows for url, rows in locations.items()},
            "pages": self.pages,
            "budget": session.budget.report(),
            "dropped": self.dropped,
        }

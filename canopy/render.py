"""Replay captured representations in a fresh, network-isolated browser context."""

from collections import Counter
from playwright.sync_api import sync_playwright, Error
from .errors import AuditError
from .extract import extract
from .urls import normalize, origin, public

COLLECT = """() => {
    const nav = performance.getEntriesByType('navigation')[0];
    const root = document.documentElement;
    if (!root || root.outerHTML.length > 1048576) return null;
    return {
        html: root.outerHTML,
        dom_ms: nav ? Math.round(nav.domContentLoadedEventEnd) : null,
        overflow_px: Math.max(0, root.scrollWidth - window.innerWidth),
        layout_shift: Math.round(window.__canopyShift * 1000) / 1000,
        viewport: window.innerWidth
    };
}"""


class Renderer:
    def __enter__(self):
        try:
            self.playwright = sync_playwright().start()
            self.browser = self.playwright.chromium.launch(
                proxy={"server": "http://127.0.0.1:1", "bypass": "<-loopback>"},
                args=["--disable-background-networking"],
                timeout=15000,
            )
        except Error as exc:
            if hasattr(self, "playwright"):
                self.playwright.stop()
            raise AuditError("browser-unavailable") from exc
        return self

    def __exit__(self, *_):
        self.browser.close()
        self.playwright.stop()

    def capture(self, session, url, response, static):
        assets = {url: response}
        resource_trace = []
        for kind, key in (("script", "scripts"), ("stylesheet", "styles")):
            for src in static[key][:16]:
                resource_trace.append(len(session.trace))
                if origin(src) != origin(url):
                    session.deny(src, kind, "cross-origin-resource")
                    continue
                result = session.request(src, kind)
                if result and result.status == 200:
                    assets[src] = result
        if session.budget.remaining() <= 0:
            raise AuditError("time-limit")
        context = self.browser.new_context(
            service_workers="block", viewport={"width": 390, "height": 844}
        )
        counts = Counter()
        blocked = Counter()
        try:

            def route(request):
                req = request.request
                try:
                    key = normalize(req.url)
                except AuditError:
                    key = ""
                if (
                    req.method != "GET"
                    or key not in assets
                    or req.resource_type not in ("document", "script", "stylesheet")
                ):
                    counts["blocked_resources"] += 1
                    blocked[req.resource_type] += 1
                    request.abort()
                    return
                item = assets[key]
                headers = {
                    k: v
                    for k, v in item.headers.items()
                    if k in ("content-type", "content-security-policy", "x-content-type-options")
                }
                request.fulfill(status=200, headers=headers, body=item.body)

            context.route("**/*", route)
            context.route_web_socket("**/*", lambda ws: ws.close())
            page = context.new_page()
            page.on("pageerror", lambda _: counts.update(["script_errors"]))
            page.on(
                "console",
                lambda m: counts.update(["console_errors"]) if m.type == "error" else None,
            )
            page.add_init_script("""window.__canopyShift = 0;
                new PerformanceObserver(list => {
                    for (const e of list.getEntries()) if (!e.hadRecentInput) window.__canopyShift += e.value;
                }).observe({type:"layout-shift", buffered:true})""")
            page.set_default_timeout(min(4000, int(session.budget.remaining() * 1000) or 1))
            page.goto(url, wait_until="domcontentloaded")
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            page.wait_for_timeout(180)
            if page.url != url or session.budget.remaining() <= 0:
                raise AuditError("navigation-or-time-limit")
            data = page.evaluate(COLLECT)
            if not data or len(data["html"].encode()) > 1_048_576:
                raise AuditError("dom-limit")
            rendered = extract(data.pop("html").encode(), url, response.headers)
            for name in ("script_errors", "console_errors", "blocked_resources"):
                data[name] = counts[name]
            data["resource_trace"] = resource_trace
            data["blocked_by_type"] = dict(sorted(blocked.items()))
            data["script_limit"] = len(static["scripts"]) > 16
            data["style_limit"] = len(static["styles"]) > 16
            data["final_url"] = public(url)
            return rendered, data
        except Error as exc:
            raise AuditError("render-failed") from exc
        finally:
            context.close()

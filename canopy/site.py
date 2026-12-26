"""Owned loopback site with versioned, inspectable route metadata."""

from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from datetime import timedelta
from .policy import now
from .urls import digest

V0 = {"bounce": "/loop", "guide": ["/guide", "/wrong"]}
V1 = {**V0, "bounce": "/leaf"}
V2 = {**V1, "guide": ["/guide"]}
VERSIONS = [V0, V1, V2]
PATHS = ["/", "/guide", "/leaf", "/spa", "/retired", "/archive", "/loop", "/cycle-a", "/cycle-b"]


def document(title, links=(), tags="", body=""):
    anchors = "".join(f'<a href="{u}">{u}</a>' for u in links)
    return f"""<!doctype html><html lang="en"><head><meta name="viewport" content="width=device-width">
    <title>{title}</title>{tags}</head><body><nav>{anchors}</nav><main><h1>{title}</h1>{body}</main></body></html>"""


def canonical(*paths):
    return "".join(f'<link rel="canonical" href="{p}">' for p in paths)


def routes(site, version):
    urls = "".join(f"<url><loc>{site}{p}</loc><lastmod>2022-01-01</lastmod></url>" for p in PATHS)
    sitemap = f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>'
    return {
        "/robots.txt": (
            "text/plain",
            f"User-agent: *\nDisallow: /hidden\nSitemap: {site}/sitemap.xml",
        ),
        "/sitemap.xml": ("application/xml", sitemap),
        "/": (
            "text/html",
            document(
                "Field notes",
                ["/guide", "/loop", "/retired", "/hidden"],
                body='<script src="/nav.js"></script>',
            ),
        ),
        "/nav.js": (
            "text/javascript",
            """addEventListener("DOMContentLoaded", () => {
            document.querySelector('nav').insertAdjacentHTML('beforeend','<a href="/spa">Survey</a>');
        })""",
        ),
        "/guide": (
            "text/html",
            document(
                "Guide",
                ["/"],
                canonical(*version["guide"]),
                '<img src="/image"><script type="application/ld+json">{"@type":"Article"}</script>',
            ),
        ),
        "/wrong": (
            "text/html",
            document("Wrong destination", tags='<meta name="robots" content="noindex">'),
        ),
        "/leaf": ("text/html", document("Leaf", ["/"], '<link rel="next" href="/leaf">')),
        "/spa": (
            "text/html",
            document(
                "Survey",
                body="""<script>
            document.head.insertAdjacentHTML("beforeend",'<link rel="canonical" href="/spa">');
            document.querySelector("main").append("Client route");
            throw Error("fixture");
            </script>""",
            ),
        ),
        "/retired": (
            "text/html",
            document("Retired", tags='<meta name="robots" content="noindex">'),
        ),
        "/archive": ("text/html", document("Leaf")),
        "/cycle-a": ("text/html", document("Cycle A", tags=canonical("/cycle-b"))),
        "/cycle-b": ("text/html", document("Cycle B", tags=canonical("/cycle-a"))),
        "/loop": ("redirect", "/bounce"),
        "/bounce": ("redirect", version["bounce"]),
    }


@contextmanager
def site(build):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            requests.append(self.path)
            kind, body = table.get(self.path, ("missing", ""))
            if kind == "retry":
                table[self.path] = ("text/html", body)
                self.send_response(503)
                body = ""
            elif kind == "redirect":
                self.send_response(302)
                self.send_header("Location", body)
                body = ""
            elif kind == "missing":
                self.send_response(404)
            else:
                data = body.encode()
                etag = '"' + digest(data) + '"'
                if self.headers.get("If-None-Match") == etag:
                    self.send_response(304)
                    self.send_header("ETag", etag)
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("ETag", etag)
                self.send_header("Last-Modified", "Tue, 02 Jan 2024 00:00:00 GMT")
                self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body.encode())))
            self.end_headers()
            self.wfile.write(body.encode())

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        base = f"http://127.0.0.1:{server.server_port}"
        table = build(base)
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        thread.start()
        try:
            yield base, table, requests
        finally:
            server.shutdown()
            thread.join()


def config(base, **options):
    return {
        "version": 1,
        "origins": [base],
        "seeds": [base + "/"],
        "delay_ms": 0,
        "start": (now() - timedelta(seconds=5)).isoformat(),
        "end": (now() + timedelta(hours=1)).isoformat(),
        "render": True,
        **options,
    }

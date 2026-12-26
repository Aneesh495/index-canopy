"""Validate capture structure independently of the report generator."""

import re
from .errors import AuditError
from .urls import normalize

HEX = re.compile(r"[0-9a-f]{64}")


def valid_url(value):
    if not isinstance(value, str) or normalize(value) != value:
        raise AuditError("invalid-record-url")
    if "?" in value and not re.fullmatch(r"[^?]+\?q-[0-9a-f]{64}", value):
        raise AuditError("unredacted")


def check_view(view):
    for key in ("dom_hash", "title_hash", "text_hash"):
        if key == "text_hash" and view[key] is None:
            continue
        if not HEX.fullmatch(view[key]):
            raise AuditError("invalid-digest")
    for kind, urls in view["edges"].items():
        if kind not in ("canonical", "link", "nofollow", "prev", "next") and not kind.startswith(
            "alternate:"
        ):
            raise AuditError("invalid-edge")
        if urls != sorted(set(urls)):
            raise AuditError("invalid-edge-order")
        for url in urls:
            valid_url(url)
    for field in ("scripts", "styles"):
        for url in view.get(field, []):
            valid_url(url)
    if not set(view["meta"] + view["header"]) <= set(view["flags"]):
        raise AuditError("directive-mismatch")


def validate_shape(raw):
    required = {
        "version",
        "started",
        "finished",
        "origins",
        "seeds",
        "limits",
        "robots",
        "trace",
        "sitemaps",
        "locations",
        "pages",
        "budget",
        "dropped",
        "exclusions",
    }
    if not required <= raw.keys() or raw.keys() - required - {"inclusions"}:
        raise AuditError("snapshot-schema")
    for name in ("seeds", "exclusions", "inclusions"):
        for value in raw.get(name, []):
            valid_url(value)
    for url, page in raw["pages"].items():
        valid_url(url)
        if "redirect" in page:
            valid_url(page["redirect"])
        for field in ("static", "rendered"):
            if field in page:
                check_view(page[field])
    for url, entries in raw["locations"].items():
        valid_url(url)
        for item in entries:
            valid_url(item["map"])
    for m in raw["sitemaps"]:
        valid_url(m["url"])

"""Compare semantic observations instead of HTML serializer whitespace."""

from .errors import AuditError


def delta(static, rendered):
    changes = {}
    left, right = static["edges"], rendered["edges"]
    for kind in sorted(left.keys() | right.keys()):
        before, after = set(left.get(kind, ())), set(right.get(kind, ()))
        if before != after:
            changes[kind] = {"added": sorted(after - before), "removed": sorted(before - after)}
    fields = ("title_hash", "text_hash", "schema", "flags", "checks", "meta", "errors")
    return {
        "edges": changes,
        "fields": [name for name in fields if static[name] != rendered[name]],
        "changed_elements": rendered["elements"] - static["elements"],
        "changed_headings": rendered["headings"] - static["headings"],
    }


def compare_dom(page):
    if "rendered" not in page or "static" not in page:
        raise AuditError("missing-dom")
    return delta(page["static"], page["rendered"])

"""Dry-run typed route edits on an immutable, verified snapshot."""

from copy import deepcopy
from .analysis import evaluate
from .errors import AuditError
from .graph import effective
from .records import fingerprint
from .urls import public, normalize, origin


def compare(before, after):
    old, new = before["routes"], after["routes"]
    rows = {}
    for url in sorted(old.keys() | new.keys()):
        a, b = old.get(url), new.get(url)
        if a != b:
            rows[url] = {"before": a, "after": b}
    return {
        "eligible_before": before["eligible"],
        "eligible_after": after["eligible"],
        "reachable_before": before["reachable"],
        "reachable_after": after["reachable"],
        "added": sorted(new.keys() - old.keys()),
        "removed": sorted(old.keys() - new.keys()),
        "routes": rows,
    }


def predict(record, changes):
    snapshot = deepcopy(record["snapshot"])
    pages = snapshot["pages"]
    if not isinstance(changes, list) or not 1 <= len(changes) <= 128:
        raise AuditError("invalid-change-set")
    patches = []
    touched = set()
    for change in changes:
        if not isinstance(change, dict) or set(change) != {"url", "op", "value"}:
            raise AuditError("invalid-change")
        url, op, value = change["url"], change["op"], change["value"]
        if url not in pages or op not in (
            "canonical",
            "link",
            "redirect",
            "noindex",
            "remove-sitemap",
        ):
            raise AuditError("invalid-change")
        if (url, op) in touched:
            raise AuditError("duplicate-change")
        touched.add((url, op))
        page = pages[url]
        view = effective(page)
        if op in ("canonical", "link", "redirect"):
            if (
                not isinstance(value, str)
                or value not in pages
                or origin(value) not in snapshot["origins"]
            ):
                raise AuditError("unknown-target")
            if "?" in value or normalize(value) != value or public(value) != value:
                raise AuditError("invalid-target")
        if op == "redirect" and page.get("redirect"):
            old = page["redirect"]
            page["redirect"] = value
        elif op == "remove-sitemap" and value is None and url in snapshot["locations"]:
            old = snapshot["locations"].pop(url)
        elif op == "noindex" and view and type(value) is bool:
            old = "noindex" in view["flags"]
            if not value and (
                "noindex" in view["header"] or "none" in view["header"] + view["meta"]
            ):
                raise AuditError("conflicting-directive")
            for key in ("meta", "flags"):
                flags = set(view[key])
                view[key] = sorted(flags | {"noindex"} if value else flags - {"noindex"})
        elif op in ("link", "canonical") and view:
            old = view["edges"].get(op, [])
            view["edges"][op] = [value] if op == "canonical" else sorted(set(old) | {value})
        else:
            raise AuditError("inapplicable-change")
        patches.append({"op": op, "url": url, "old": old, "value": value, "trace": page["trace"]})
    report = evaluate(snapshot)
    return {
        "version": 1,
        "kind": "simulation",
        "source": fingerprint(record),
        "patches": patches,
        "delta": compare(record["report"], report),
        "report": report,
    }


def verify_plan(record, plan):
    if plan.get("kind") != "simulation" or plan.get("source") != fingerprint(record):
        raise AuditError("plan-source")
    changes = [{k: patch[k] for k in ("url", "op", "value")} for patch in plan["patches"]]
    if predict(record, changes) != plan:
        raise AuditError("plan-mismatch")
    return plan


def replay(before, after):
    a, b = before["snapshot"], after["snapshot"]
    keys = ("origins", "seeds", "limits", "exclusions", "inclusions")
    if any(a.get(key, []) != b.get(key, []) for key in keys):
        raise AuditError("incompatible-replay")
    changes = compare(before["report"], after["report"])

    def state(page):
        return page.get("status"), page.get("redirect"), page.get("static", {}).get("dom_hash")

    changes["changed_responses"] = sorted(
        u
        for u in a["pages"].keys() & b["pages"].keys()
        if state(a["pages"][u]) != state(b["pages"][u])
    )
    common = a["pages"].keys() & b["pages"].keys()
    changes["changed_dom"] = sorted(
        u
        for u in common
        if a["pages"][u].get("rendered", {}).get("dom_hash")
        != b["pages"][u].get("rendered", {}).get("dom_hash")
    )
    changes["eligibility_gains"] = sorted(
        u
        for u, row in after["report"]["routes"].items()
        if row["eligible"] and not before["report"]["routes"].get(u, {}).get("eligible")
    )
    changes["eligibility_losses"] = sorted(
        u
        for u, row in before["report"]["routes"].items()
        if row["eligible"] and not after["report"]["routes"].get(u, {}).get("eligible")
    )
    changes["before_hash"] = fingerprint(before)
    changes["after_hash"] = fingerprint(after)
    return changes

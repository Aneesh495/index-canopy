"""An auditable sitemap patch for a supplied, owned XML document."""

from difflib import unified_diff
from xml.etree import ElementTree
from defusedxml import ElementTree as safe_xml
from .errors import AuditError
from .sitemap import parse, NS
from .urls import digest, normalize, public
from .records import fingerprint


def sitemap_patch(record, source, content, remove):
    snapshot = record["snapshot"]
    source = normalize(source)
    if public(source) != source or not remove or len(set(remove)) != len(remove):
        raise AuditError("invalid-patch")
    maps = [m for m in snapshot["sitemaps"] if m["url"] == source and m["state"] == "urlset"]
    if len(maps) != 1:
        raise AuditError("unknown-sitemap")
    trace = maps[0]["trace"]
    if digest(content) != snapshot["trace"][trace]["sha256"]:
        raise AuditError("stale-input")
    if content.startswith(b"\x1f\x8b"):
        raise AuditError("compressed-patch")
    index, entries, errors = parse(content, source)
    if index or errors or any(public(url) != url for url, _ in entries):
        raise AuditError("unsafe-sitemap")
    root = safe_xml.fromstring(content, forbid_dtd=True)
    deleted = set()
    for node, (url, _) in zip(list(root), entries, strict=True):
        if url in remove:
            root.remove(node)
            deleted.add(url)
    if deleted != set(remove) or not len(root):
        raise AuditError("invalid-removal")
    ElementTree.register_namespace("", NS[1:-1])
    updated = ElementTree.tostring(root, encoding="utf-8", xml_declaration=True)
    diff = list(
        unified_diff(
            content.decode().splitlines(),
            updated.decode().splitlines(),
            fromfile="sitemap.xml",
            tofile="sitemap.xml",
            lineterm="",
        )
    )
    return {
        "version": 1,
        "kind": "sitemap-patch",
        "source": fingerprint(record),
        "trace": trace,
        "removed": sorted(deleted),
        "diff": diff,
        "result_hash": digest(updated),
    }

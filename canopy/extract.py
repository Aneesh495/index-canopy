"""Extract bounded observations. Text, raw headers and script bodies stay local."""

import json
import re
from collections import defaultdict
from lxml import html, etree

from .errors import AuditError
from .urls import digest, normalize

MAX_EDGES = 4096


def directives(value):
    return sorted(
        set(
            re.findall(
                r"\b(?:nofollow|noindex|none|noarchive|nosnippet|index|follow)\b", value.lower()
            )
        )
    )


def header_directives(value):
    found = set()
    active = True
    for part in value.split(","):
        prefix, sep, rest = part.partition(":")
        if sep:
            active = prefix.strip().lower() in ("indexcanopy", "googlebot", "robots")
            part = rest
        if active:
            found.update(directives(part))
    return sorted(found)


def structured(tree):
    types, errors = set(), []
    for block in tree.xpath('//script[@type="application/ld+json"]'):
        try:
            data = json.loads(block.text or "")
            items = data if isinstance(data, list) else [data]
            for item in items:
                if not isinstance(item, dict):
                    errors.append("jsonld-object")
                    continue
                nodes = item.get("@graph", [item])
                if not isinstance(nodes, list):
                    errors.append("jsonld-graph")
                    continue
                for node in nodes:
                    name = node.get("@type") if isinstance(node, dict) else None
                    if not isinstance(name, str) or not re.fullmatch(
                        r"[A-Za-z][A-Za-z0-9]{0,63}", name
                    ):
                        errors.append("jsonld-type")
                    else:
                        types.add(name)
                        if name in ("Article", "NewsArticle") and not node.get("headline"):
                            errors.append("article-headline")
                        if name == "Product" and not node.get("name"):
                            errors.append("product-name")
        except ValueError, RecursionError:
            errors.append("jsonld-syntax")
    return sorted(types), sorted(set(errors))


def accessibility(tree):
    errors = []
    if not tree.get("lang"):
        errors.append("missing-lang")
    if not tree.xpath("//title[normalize-space()]"):
        errors.append("missing-title")
    if tree.xpath("//img[not(@alt)]"):
        errors.append("missing-alt")
    if tree.xpath(
        "//a[@href and not(normalize-space()) and not(@aria-label) and not(@aria-labelledby) and not(.//img[@alt])]"
    ):
        errors.append("empty-link")
    labels = set(tree.xpath("//label/@for"))
    if any(
        c.get("id") not in labels
        for c in tree.xpath(
            "//input[not(@type='hidden') and not(@aria-label) and not(@aria-labelledby) and not(ancestor::label)]"
        )
    ):
        errors.append("unlabelled-input")
    if not tree.xpath('//meta[translate(@name,"VIEWPORT","viewport")="viewport"]'):
        errors.append("missing-viewport")
    return errors


def extract(body, url, headers):
    try:
        tree = html.document_fromstring(body, parser=html.HTMLParser(no_network=True))
    except (etree.ParserError, ValueError) as exc:
        raise AuditError("invalid-html") from exc
    base = url
    errors = []
    if bases := tree.xpath("//base[@href]/@href"):
        try:
            base = normalize(bases[0], url)
        except AuditError:
            errors.append("invalid-base")
    edges = defaultdict(set)
    scripts = set()
    styles = set()
    elements = tree.xpath("//a[@href] | //link[@href] | //script[@src]")
    if len(elements) > MAX_EDGES:
        raise AuditError("edge-limit")
    for element in elements:
        rel = set(element.get("rel", "").lower().split())
        raw = element.get("src") if element.tag == "script" else element.get("href")
        try:
            dest = normalize(raw.strip(), base)
        except AuditError:
            continue
        if element.tag == "script":
            scripts.add(dest)
        elif element.tag == "link" and "stylesheet" in rel:
            styles.add(dest)
        elif element.tag == "a":
            edges["nofollow" if "nofollow" in rel else "link"].add(dest)
        for kind in rel & {"canonical", "prev", "next"}:
            edges[kind].add(dest)
        if "alternate" in rel and element.get("hreflang"):
            lang = element.get("hreflang").lower()
            if re.fullmatch(r"[a-z]{1,8}(?:-[a-z0-9]{1,8})*", lang):
                edges["alternate:" + lang].add(dest)
            else:
                errors.append("invalid-hreflang")
    for match in re.finditer(
        r'<([^>]+)>\s*;\s*rel\s*=\s*"?canonical"?', headers.get("link", ""), re.I
    ):
        try:
            edges["canonical"].add(normalize(match[1], url))
        except AuditError:
            errors.append("invalid-canonical")
    meta = set()
    for node in tree.xpath("//meta[@name]"):
        if node.get("name").lower() in ("robots", "googlebot", "indexcanopy"):
            meta.update(directives(node.get("content", "")))
    header = header_directives(headers.get("x-robots-tag", ""))
    flags = sorted(meta | set(header))
    if "none" in flags:
        flags = sorted(set(flags) | {"noindex", "nofollow"})
    types, schema_errors = structured(tree)
    content = " ".join(
        " ".join(
            tree.xpath("//body//text()[not(ancestor::script or ancestor::style or ancestor::nav)]")
        ).split()
    )
    return {
        "elements": int(tree.xpath("count(//*)")),
        "headings": int(tree.xpath("count(//h1|//h2|//h3|//h4|//h5|//h6)")),
        "edges": {key: sorted(values) for key, values in edges.items()},
        "scripts": sorted(scripts),
        "styles": sorted(styles),
        "meta": sorted(meta),
        "header": header,
        "flags": flags,
        "schema": types,
        "errors": sorted(set(errors + schema_errors)),
        "checks": accessibility(tree),
        "text_hash": digest(content.encode()) if content else None,
        "dom_hash": digest(body),
        "title_hash": digest(tree.xpath("string(//title)").encode()),
    }

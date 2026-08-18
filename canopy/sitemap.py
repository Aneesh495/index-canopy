"""Bounded sitemap and sitemap-index reader."""

from datetime import date, datetime
import gzip
import re
from zlib import error as ZlibError
from io import BytesIO
from defusedxml import ElementTree as xml
from defusedxml.common import DefusedXmlException
from xml.etree.ElementTree import ParseError

from .errors import AuditError
from .urls import normalize, origin

NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


def modified(value):
    if not value:
        return None
    try:
        if not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2}))?", value
        ):
            raise ValueError()
        if len(value) == 10:
            return date.fromisoformat(value).isoformat()
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            raise ValueError()
        return dt.isoformat()
    except ValueError as exc:
        raise AuditError("invalid-lastmod") from exc


def unpack(body):
    if not body.startswith(b"\x1f\x8b"):
        return body
    try:
        with gzip.GzipFile(fileobj=BytesIO(body)) as stream:
            result = stream.read(4_194_305)
    except (OSError, EOFError, ValueError, ZlibError) as exc:
        raise AuditError("invalid-compressed-map") from exc
    if len(result) > 4_194_304:
        raise AuditError("map-uncompressed-limit")
    return result


def parse(body, source):
    body = unpack(body)
    try:
        root = xml.fromstring(body, forbid_dtd=True)
    except (ParseError, DefusedXmlException, ValueError) as exc:
        raise AuditError("invalid-xml") from exc
    if root.tag not in (NS + "sitemapindex", NS + "urlset"):
        raise AuditError("invalid-sitemap")
    index = root.tag == NS + "sitemapindex"
    if len(root) > 50000:
        raise AuditError("sitemap-limit")
    entries, problems = [], []
    for number, item in enumerate(root, 1):
        try:
            if item.tag != NS + ("sitemap" if index else "url"):
                raise AuditError("invalid-entry")
            locs = item.findall(NS + "loc")
            raw = locs[0].text if len(locs) == 1 else None
            if not raw or len(raw) >= 2048 or "#" in raw:
                raise AuditError("invalid-location")
            url = normalize(raw)
            if origin(url) != origin(source):
                raise AuditError("sitemap-origin")
            if len(item.findall(NS + "lastmod")) > 1:
                raise AuditError("invalid-lastmod")
            if not index:
                priority = item.findtext(NS + "priority")
                if priority is not None and not re.fullmatch(
                    r"(?:0(?:\.\d+)?|1(?:\.0+)?)", priority
                ):
                    raise AuditError("invalid-priority")
                freq = item.findtext(NS + "changefreq")
                if freq is not None and freq not in (
                    "always",
                    "hourly",
                    "daily",
                    "weekly",
                    "monthly",
                    "yearly",
                    "never",
                ):
                    raise AuditError("invalid-changefreq")
            date_value = modified(item.findtext(NS + "lastmod"))
            entries.append((url, date_value))
        except AuditError as exc:
            problems.append({"entry": number, "code": exc.code})
    return index, entries, problems

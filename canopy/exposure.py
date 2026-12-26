"""Optional Search Console observations. Dates are Pacific calendar days."""

from datetime import date, timedelta
from math import isfinite
from statistics import median, quantiles
from urllib.parse import quote
from urllib.request import Request, build_opener, HTTPRedirectHandler, HTTPSHandler
from urllib.error import URLError
import json
import re

from .errors import AuditError
from .http import tls_context
from .urls import normalize

METRICS = ("clicks", "impressions", "ctr", "position")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def call(path, token, body=None):
    payload = json.dumps(body).encode() if body else None
    request = Request(
        "https://www.googleapis.com/webmasters/v3/" + path,
        data=payload,
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
    )
    try:
        with build_opener(NoRedirect, HTTPSHandler(context=tls_context())).open(
            request, timeout=15
        ) as response:
            data = response.read(2_000_001)
            if len(data) > 2_000_000:
                raise AuditError("console-limit")
            return json.loads(data)
    except (OSError, ValueError, URLError) as exc:
        raise AuditError("console-unavailable") from exc


def interval(start, end):
    if not isinstance(start, str) or not isinstance(end, str):
        raise AuditError("invalid-interval")
    try:
        first, last = date.fromisoformat(start), date.fromisoformat(end)
    except ValueError as exc:
        raise AuditError("invalid-interval") from exc
    if first.isoformat() != start or last.isoformat() != end or not 0 <= (last - first).days <= 540:
        raise AuditError("invalid-interval")
    return first, last


def observe(rows, start, end, deployments, source):
    first, last = interval(start, end)
    if not isinstance(rows, list) or not isinstance(deployments, dict):
        raise AuditError("invalid-observations")
    releases = sorted(deployments)
    for day in releases:
        if date.fromisoformat(day).isoformat() != day or not re.fullmatch(
            r"[A-Za-z0-9._-]{1,64}", deployments[day]
        ):
            raise AuditError("invalid-deployment")
    daily = {}
    for row in rows:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("keys"), list)
            or len(row["keys"]) != 1
        ):
            raise AuditError("invalid-observation")
        key = row["keys"][0]
        if not isinstance(key, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", key):
            raise AuditError("invalid-observation")
        if key in daily or not start <= key <= end or date.fromisoformat(key).isoformat() != key:
            raise AuditError("invalid-observation")
        values = {name: row.get(name) for name in METRICS}
        for name, value in values.items():
            if value is not None and (
                type(value) not in (int, float)
                or not isfinite(value)
                or value < 0
                or value > 1e15
                or (name == "ctr" and value > 1)
            ):
                raise AuditError("invalid-metric")
        daily[key] = values
    series = []
    for offset in range((last - first).days + 1):
        key = (first + timedelta(days=offset)).isoformat()
        release = next((deployments[d] for d in reversed(releases) if d <= key), None)
        series.append(
            {
                "date": key,
                "deployment": release,
                "observed": key in daily,
                **daily.get(key, dict.fromkeys(METRICS)),
            }
        )
    return {
        "version": 1,
        "source": source,
        "deployments": deployments,
        "start": start,
        "end": end,
        "days": series,
        "seasonality": seasonal(series),
    }


def verify_exposure(record):
    if record.get("version") != 1 or record.get("source") not in (
        "search-console",
        "operator-import",
        "synthetic",
    ):
        raise AuditError("exposure-schema")
    rows = [
        {"keys": [row["date"]], **{key: row[key] for key in METRICS}}
        for row in record["days"]
        if row["observed"]
    ]
    reference = observe(
        rows, record["start"], record["end"], record["deployments"], record["source"]
    )
    if record != reference:
        raise AuditError("exposure-mismatch")
    return record


def seasonal(series):
    """Descriptive weekday spread, computed only where every weekday has eight values."""
    bins = [[] for _ in range(7)]
    for row in series:
        if row["clicks"] is not None:
            bins[date.fromisoformat(row["date"]).weekday()].append(row["clicks"])
    if min(map(len, bins)) < 8:
        return None
    result = []
    for day, values in enumerate(bins):
        q1, _, q3 = quantiles(values, n=4, method="inclusive")
        result.append(
            {
                "weekday": day,
                "observations": len(values),
                "median": median(values),
                "q1": q1,
                "q3": q3,
            }
        )
    return result


def query(property_url, start, end, deployments, token, transport=call):
    interval(start, end)
    if property_url.startswith("sc-domain:"):
        if not re.fullmatch(r"sc-domain:[a-z0-9.-]+", property_url):
            raise AuditError("invalid-property")
    elif normalize(property_url) != property_url or "?" in property_url:
        raise AuditError("invalid-property")
    if not token or not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", token):
        raise AuditError("invalid-token")
    observe([], start, end, deployments, "preflight")
    path = "sites/" + quote(property_url, safe="")
    permission = transport(path, token)
    if (
        not isinstance(permission, dict)
        or permission.get("siteUrl") != property_url
        or permission.get("permissionLevel")
        not in (
            "siteOwner",
            "siteFullUser",
            "siteRestrictedUser",
        )
    ):
        raise AuditError("property-denied")
    response = transport(
        path + "/searchAnalytics/query",
        token,
        {
            "dimensions": ["date"],
            "startDate": start,
            "endDate": end,
            "dataState": "final",
            "rowLimit": 1000,
        },
    )
    if not isinstance(response, dict) or response.get("error"):
        raise AuditError("invalid-console-response")
    return observe(response.get("rows", []), start, end, deployments, "search-console")

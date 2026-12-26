from collections import deque
from .errors import AuditError
from .session import REDIRECTS
from .sitemap import parse
from .urls import normalize, origin, public


def discover(session):
    pending = deque()
    for site, rules in session.rules.items():
        for raw in rules.maps or (site + "/sitemap.xml",):
            try:
                url = normalize(raw)
            except AuditError:
                session.robots[site].setdefault("errors", []).append("invalid-sitemap-url")
                continue
            if origin(url) != site:
                session.deny(url, "sitemap", "scope")
                continue
            pending.append((url, 0))
    seen, maps, locations = set(), [], {}
    while pending:
        url, depth = pending.popleft()
        if url in seen:
            continue
        seen.add(url)
        if depth > 5 or len(seen) > 128:
            session.deny(url, "sitemap", "map-limit")
            break
        result = session.request(url, "sitemap")
        record = {"url": public(url), "trace": len(session.trace) - 1, "problems": []}
        maps.append(record)
        if not result:
            record["state"] = "unavailable"
            continue
        if result.status in REDIRECTS:
            record["state"] = "redirect"
            try:
                next_url = normalize(result.headers["location"], url)
                if origin(next_url) != origin(url):
                    session.deny(next_url, "sitemap", "scope")
                else:
                    pending.append((next_url, depth + 1))
            except (KeyError, AuditError):
                record["state"] = "invalid-redirect"
            continue
        if result.status != 200:
            record["state"] = "http-" + str(result.status)
            continue
        try:
            index, entries, errors = parse(result.body, url)
        except AuditError as exc:
            record["state"] = exc.code
            continue
        record.update(state="index" if index else "urlset", problems=errors, count=len(entries))
        for child, updated in entries:
            if index:
                pending.append((child, depth + 1))
            else:
                locations.setdefault(child, []).append({"map": public(url), "lastmod": updated})
            if len(locations) >= 40000 or len(pending) >= 512:
                record["state"] = "map-limit"
                return maps, locations
    return maps, locations

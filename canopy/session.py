"""Admission, per-attempt trace and in-memory conditional representations."""

from .budget import Budget
from .errors import AuditError
from .http import MAX_BODY, Response, fetch
from .robots import Rules, parse
from .urls import origin, normalize, public, digest

REDIRECTS = {301, 302, 303, 307, 308}


class Session:
    def __init__(self, policy, cache=None, transport=fetch):
        self.policy = policy
        self.budget = Budget(policy)
        self.transport = transport
        self.cache = cache if cache is not None else {}
        self.trace = []
        self.trace_bytes = 0
        self.rules = {}
        self.robots = {}
        self.paused = set()

    def _event(self, url, kind, **data):
        self.trace_bytes += len(url) + 300
        if self.trace_bytes > 20_000_000:
            raise AuditError("trace-limit")
        self.trace.append({"id": len(self.trace), "url": public(url), "kind": kind, **data})

    def deny(self, url, kind, reason, line=0):
        if origin(url) in self.budget.meters:
            self.budget.meters[origin(url)].denied += 1
        self._event(url, kind, action="denied", reason=reason, line=line)

    def request(self, url, kind):
        site = origin(url)
        if site not in self.budget.meters:
            self.deny(url, kind, "scope")
            return None
        if site in self.paused:
            self.deny(url, kind, "origin-paused")
            return None
        if reason := self.policy.admitted(url, kind):
            self.deny(url, kind, reason)
            return None
        if kind != "robots":
            allowed, line = self.rules[site].decide(url)
            if not allowed:
                self.deny(url, kind, "robots", line)
                return None
        else:
            line = 0
        meter = self.budget.meters[site]
        previous = self.cache.get(url)
        validators = previous.validators() if previous else {}
        if previous and "no-store" in previous.headers.get("cache-control", "").lower():
            self.cache.pop(url)
            previous = None
            validators = {}
        for attempt in range(self.policy.retries + 1):
            try:
                timeout, available = self.budget.reserve(site, attempt > 0)
            except AuditError as exc:
                self.deny(url, kind, exc.code)
                return None
            limit = min(MAX_BODY + 1, available)
            try:
                result = self.transport(url, timeout, limit, validators)
            except AuditError as exc:
                self._event(
                    url,
                    kind,
                    action="sent",
                    line=line,
                    status=None,
                    size=0,
                    error=exc.code,
                    attempt=attempt,
                    conditional=bool(validators),
                )
                if exc.code == "network" and attempt < self.policy.retries:
                    continue
                return None
            size = len(result.body)
            meter.body_bytes += size
            status = result.status
            error = None
            if size >= limit:
                error = "body-limit"
            elif status == 304:
                if not validators:
                    error = "unexpected-304"
                elif (
                    "etag" in result.headers
                    and "If-None-Match" in validators
                    and (
                        result.headers["etag"].removeprefix("W/")
                        != validators["If-None-Match"].removeprefix("W/")
                    )
                ):
                    error = "validator-mismatch"
                else:
                    meter.cache_hits += 1
                    result = Response(
                        previous.status, previous.headers | result.headers, previous.body
                    )
            self._event(
                url,
                kind,
                action="sent",
                line=line,
                status=status,
                size=size,
                error=error,
                attempt=attempt,
                conditional=bool(validators),
                sha256=digest(result.body),
            )
            if error:
                self.cache.pop(url, None)
                return None
            if status == 429 or (status == 503 and "retry-after" in result.headers):
                self.paused.add(site)
                return result
            if (
                status in (502, 503, 504)
                and attempt < self.policy.retries
                and "retry-after" not in result.headers
            ):
                continue
            if (
                result.status == 200
                and "no-store" not in result.headers.get("cache-control", "").lower()
            ):
                self.cache[url] = result
            else:
                self.cache.pop(url, None)
            return result

    def load_rules(self, site):
        url = site + "/robots.txt"
        rules = Rules((), (), "", closed=True)
        start = len(self.trace)
        status = "unreachable"
        for _ in range(6):
            result = self.request(url, "robots")
            if not result:
                break
            if result.status in REDIRECTS and result.headers.get("location"):
                try:
                    url = normalize(result.headers["location"], url)
                    if origin(url) != site:
                        self.deny(url, "robots", "scope")
                        break
                except AuditError:
                    break
                continue
            if result.status in (404, 410):
                rules = Rules((), (), "*")
                status = "absent"
            elif result.status == 200:
                content_type = (
                    result.headers.get("content-type", "text/plain").split(";")[0].lower()
                )
                if content_type != "text/plain":
                    status = "invalid-robots-type"
                    break
                try:
                    rules = parse(result.body)
                    status = "loaded"
                except AuditError as exc:
                    status = exc.code
            break
        self.rules[site] = rules
        self.robots[site] = {
            "status": status,
            "group": rules.agent,
            "trace": list(range(start, len(self.trace))),
            "lines": [r.line for r in rules.entries],
            "rules": [
                {"line": r.line, "allow": r.allow, "pattern_hash": digest(r.pattern.encode())}
                for r in rules.entries
            ],
        }

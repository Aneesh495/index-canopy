"""RFC 9309 groups and octet matching with bounded wildcard evaluation."""

from dataclasses import dataclass
import re

from .errors import AuditError
from .urls import octets, target

AGENT = "IndexCanopy"
MAX_BYTES = 512000


@dataclass(frozen=True)
class Rule:
    pattern: str
    allow: bool
    line: int

    def matches(self, path):
        pattern = self.pattern
        anchored = pattern.endswith("$")
        if anchored:
            pattern = pattern[:-1]
        head, *rest = pattern.split("*")
        if not path.startswith(head):
            return False
        offset = len(head)
        if anchored and rest:
            tail = rest.pop()
            if not path.endswith(tail):
                return False
            path = path[: len(path) - len(tail)]
            if offset > len(path):
                return False
        for part in rest:
            start = path.find(part, offset)
            if start == -1:
                return False
            offset = start + len(part)
        return not anchored or offset == len(path) or "*" in pattern


@dataclass(frozen=True)
class Rules:
    entries: tuple
    maps: tuple
    agent: str
    closed: bool = False

    def decide(self, url):
        if target(url) == "/robots.txt":
            return True, 0
        if self.closed:
            return False, 0
        matches = (r for r in self.entries if r.matches(target(url)))
        best = max(matches, key=lambda r: (len(r.pattern), r.allow), default=None)
        return (best.allow, best.line) if best else (True, 0)


def parse(body, agent=AGENT):
    if len(body) > MAX_BYTES:
        raise AuditError("robots-too-large")
    groups = []
    maps = []
    agents, rules, seen = [], [], False
    for line, raw in enumerate(body.decode("utf-8-sig", "replace").splitlines(), 1):
        key, sep, value = raw.split("#", 1)[0].partition(":")
        if not sep:
            continue
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent" and re.fullmatch(r"[a-zA-Z_-]+|\*", value):
            if seen:
                groups.append((agents, rules))
                agents, rules, seen = [], [], False
            agents.append(value.lower())
        elif key == "sitemap" and value:
            maps.append(value)
        elif key in ("allow", "disallow") and agents:
            seen = True
            if value.startswith("/") and not re.search(r"[\x00-\x20\x7f\ufffd]", value):
                rules.append(Rule(octets(value), key == "allow", line))
    groups.append((agents, rules))
    selected = agent.lower() if any(agent.lower() in a for a, _ in groups) else "*"
    entries = tuple(r for names, group in groups if selected in names for r in group)
    if len(entries) > 4096 or len(maps) > 64:
        raise AuditError("robots-rule-limit")
    return Rules(entries, tuple(maps), selected)

"""One identity for scheduling, policy checks and graph edges."""

import re
from hashlib import sha256
from urllib.parse import quote, urljoin, urlsplit, urlunsplit

from .errors import AuditError

_ESCAPE = re.compile(r"%([0-9a-fA-F]{2})")
_UNRESERVED = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-._~"


def octets(value: str) -> str:
    def decode(match):
        char = chr(int(match[1], 16))
        return char if char in _UNRESERVED else "%" + match[1].upper()

    return _ESCAPE.sub(decode, quote(value, safe="/?%:@!$&'()*+,;="))


def normalize(raw: str, base: str = "") -> str:
    if not isinstance(raw, str) or len(raw) > 4096 or re.search(r"[\x00-\x20\x7f\\]", raw):
        raise AuditError("invalid-url")
    try:
        parts = urlsplit(urljoin(base, raw))
        host = parts.hostname
        port = parts.port
        if (
            parts.scheme not in ("http", "https")
            or not host
            or "@" in parts.netloc
            or port == 0
            or "%" in host
            or re.search(r"%(?![\da-fA-F]{2})", parts.path + parts.query)
        ):
            raise AuditError("invalid-url")
        host = host.encode("idna").decode("ascii").lower()
        if ":" in host:
            host = f"[{host}]"
        elif not re.fullmatch(r"[a-z0-9.-]+", host):
            raise AuditError("invalid-url")
        if port and port != {"http": 80, "https": 443}[parts.scheme]:
            host += f":{port}"
        path = octets(parts.path or "/")
        if any(p in (".", "..") for p in path.split("/")):
            raise AuditError("invalid-url")
        value = urlunsplit((parts.scheme, host, path, octets(parts.query), ""))
        if len(value) > 4096:
            raise AuditError("invalid-url")
        return value
    except (ValueError, UnicodeError) as exc:
        raise AuditError("invalid-url") from exc


def origin(url: str) -> str:
    parts = urlsplit(url)
    return parts.scheme + "://" + parts.netloc


def target(url: str) -> str:
    return url[len(origin(url)) :]


def public(url: str) -> str:
    """Retain distinct query variants without exporting keys or values."""
    path, mark, query = url.partition("?")
    # Prevent common credential-bearing paths from being copied into an exported artifact.
    path = re.sub(
        r"(?i)(/(?:token|secret|password|reset|apikey|api-key|session|auth)/)([^/]+)",
        lambda m: m[1] + "redacted-" + digest(m[2].encode()),
        path,
    )
    path = re.sub(
        r"(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|eyJ[\w-]+\.[\w-]+\.[\w-]+)",
        lambda m: "redacted-" + digest(m[0].encode()),
        path,
    )
    if not mark:
        return path
    return path + "?q-" + sha256(query.encode()).hexdigest()


def digest(data: bytes) -> str:
    return sha256(data).hexdigest()

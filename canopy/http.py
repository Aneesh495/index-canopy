"""A single, non-redirecting HTTP hop. The caller authorizes each attempt."""

from dataclasses import dataclass
from http.client import HTTPConnection, HTTPSConnection, HTTPException
from urllib.parse import urlsplit
import ssl
import truststore
from .errors import AuditError
from .robots import AGENT
from .urls import target

IDENTITY = f"{AGENT}/0.1 (+https://github.com/Aneesh495/index-canopy)"
MAX_BODY = 1_048_576


@dataclass(frozen=True)
class Response:
    status: int
    headers: dict
    body: bytes

    def validators(self):
        result = {}
        for name, outgoing in (("etag", "If-None-Match"), ("last-modified", "If-Modified-Since")):
            if value := self.headers.get(name):
                result[outgoing] = value
        return result


def tls_context():
    return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)


def fetch(url, timeout, limit, conditional):
    parts = urlsplit(url)
    if parts.scheme == "https":
        connection = HTTPSConnection(
            parts.hostname, parts.port, timeout=timeout, context=tls_context()
        )
    else:
        connection = HTTPConnection(parts.hostname, parts.port, timeout=timeout)
    try:
        connection.request(
            "GET",
            target(url),
            headers={
                "User-Agent": IDENTITY,
                "Accept-Encoding": "identity",
                "Connection": "close",
                **conditional,
            },
        )
        result = connection.getresponse()
        headers = {}
        for name, value in result.getheaders():
            name = name.lower()
            headers[name] = headers[name] + ", " + value if name in headers else value
        if headers.get("content-encoding", "identity").lower() != "identity":
            raise AuditError("encoded-body")
        body = result.read(limit)
        return Response(result.status, headers, body)
    except ssl.SSLCertVerificationError as exc:
        raise AuditError("tls-verification") from exc
    except (OSError, HTTPException, ValueError) as exc:
        raise AuditError("network") from exc
    finally:
        connection.close()

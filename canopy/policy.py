from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlsplit

from .errors import AuditError
from .urls import normalize, origin


def now():
    return datetime.now(timezone.utc)


def timestamp(value):
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            raise ValueError()
        return dt.astimezone(timezone.utc)
    except (TypeError, ValueError, OverflowError) as exc:
        raise AuditError("invalid-window") from exc


@dataclass(frozen=True)
class Policy:
    seeds: tuple[str, ...]
    origins: tuple[str, ...]
    start: datetime
    end: datetime
    requests: int = 100
    bytes_per_origin: int = 8_000_000
    duration: int = 90
    delay_ms: int = 250
    retries: int = 1
    render: bool = False
    max_render: int = 20
    max_depth: int = 8
    exclude: tuple[str, ...] = ()
    include: tuple[str, ...] = ()

    def admitted(self, url, kind):
        if any(url.startswith(prefix) for prefix in self.exclude):
            return "excluded"
        if self.include and not any(url.startswith(prefix) for prefix in self.include):
            if kind == "robots" and url == origin(url) + "/robots.txt":
                return None
            return "path-scope"
        return None

    @classmethod
    def parse(cls, data):
        if (
            not isinstance(data, dict)
            or type(data.get("version")) is not int
            or data["version"] != 1
        ):
            raise AuditError("unsupported-config")
        try:
            fields = dict(data)
            del fields["version"]
            for key in ("origins", "seeds"):
                values = fields[key]
                if not isinstance(values, list) or not 1 <= len(values) <= 16:
                    raise AuditError("invalid-scope")
                fields[key] = tuple(normalize(v) for v in values)
            if any(urlsplit(v).path != "/" or urlsplit(v).query for v in fields["origins"]):
                raise AuditError("invalid-scope")
            fields["origins"] = tuple(map(origin, fields["origins"]))
            included = fields.get("include", [])
            if not isinstance(included, list) or len(included) > 128:
                raise AuditError("invalid-inclusion")
            fields["include"] = tuple(normalize(item) for item in included)
            if any(
                origin(item) not in fields["origins"]
                or "?" in item
                or not item.endswith("/")
                or "%" in item
                for item in fields["include"]
            ):
                raise AuditError("invalid-inclusion")
            excluded = fields.get("exclude", [])
            if not isinstance(excluded, list) or len(excluded) > 128:
                raise AuditError("invalid-exclusion")
            fields["exclude"] = tuple(normalize(item) for item in excluded)
            if any(
                origin(item) not in fields["origins"] or "?" in item for item in fields["exclude"]
            ):
                raise AuditError("invalid-exclusion")
            fields["start"] = timestamp(fields["start"])
            fields["end"] = timestamp(fields["end"])
            policy = cls(**fields)
        except (TypeError, KeyError) as exc:
            raise AuditError("invalid-config") from exc
        if len(set(policy.origins)) != len(policy.origins) or any(
            origin(url) not in policy.origins for url in policy.seeds
        ):
            raise AuditError("invalid-scope")
        if (
            policy.bytes_per_origin * len(policy.origins) > 128_000_000
            or policy.requests * len(policy.origins) > 12000
        ):
            raise AuditError("aggregate-limit")
        if any(policy.admitted(seed, "page") for seed in policy.seeds):
            raise AuditError("seed-outside-scope")
        if not policy.start <= now() < policy.end:
            raise AuditError("outside-window")
        limits = {
            "requests": (1, 10000),
            "bytes_per_origin": (512000, 64_000_000),
            "duration": (1, 1800),
            "delay_ms": (0, 60000),
            "retries": (0, 3),
            "max_render": (1, 200),
            "max_depth": (0, 32),
        }
        for name, (low, high) in limits.items():
            value = getattr(policy, name)
            if type(value) is not int or not low <= value <= high:
                raise AuditError("invalid-budget")
        if type(policy.render) is not bool:
            raise AuditError("invalid-config")
        return policy

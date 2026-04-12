from dataclasses import dataclass, asdict
from time import monotonic, sleep

from .errors import AuditError
from .policy import now


@dataclass
class Meter:
    requests: int = 0
    body_bytes: int = 0
    retry_count: int = 0
    denied: int = 0
    cache_hits: int = 0
    last: float = 0


class Budget:
    def __init__(self, policy):
        self.policy = policy
        self.started = monotonic()
        self.meters = {site: Meter() for site in policy.origins}

    def remaining(self):
        return min(
            self.policy.duration - (monotonic() - self.started),
            (self.policy.end - now()).total_seconds(),
        )

    def reserve(self, site, retry=False):
        meter = self.meters[site]
        if meter.requests >= self.policy.requests:
            raise AuditError("request-limit")
        available = self.policy.bytes_per_origin - meter.body_bytes
        if available <= 0:
            raise AuditError("byte-limit")
        wait = max(0, meter.last + self.policy.delay_ms / 1000 - monotonic())
        if wait >= self.remaining():
            raise AuditError("time-limit")
        if wait:
            sleep(wait)
        if self.remaining() <= 0 or now() < self.policy.start:
            raise AuditError("time-limit")
        meter.requests += 1
        meter.retry_count += int(retry)
        meter.last = monotonic()
        return min(5, self.remaining()), available

    def report(self):
        totals = {site: asdict(meter) for site, meter in self.meters.items()}
        for record in totals.values():
            del record["last"]
        return totals

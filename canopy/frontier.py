"""Round-robin origins, breadth-first within each origin, first observation wins."""

from collections import deque
from .urls import origin


class Frontier:
    def __init__(self, policy):
        self.queues = {site: deque() for site in policy.origins}
        self.origins = deque()
        self.seen = set()
        self.depth = policy.max_depth
        self.cap = min(40000, policy.requests * len(policy.origins) * 4 + 64)

    def offer(self, url, depth, redirects=0):
        if url in self.seen:
            return None
        if origin(url) not in self.queues:
            return "scope"
        if depth > self.depth:
            return "depth-limit"
        if redirects > 8:
            return "redirect-limit"
        if len(self.seen) >= self.cap:
            return "frontier-limit"
        queue = self.queues[origin(url)]
        if not queue:
            self.origins.append(origin(url))
        self.seen.add(url)
        queue.append((url, depth, redirects))
        return None

    def pop(self):
        site = self.origins.popleft()
        item = self.queues[site].popleft()
        if self.queues[site]:
            self.origins.append(site)
        return item

    def __bool__(self):
        return bool(self.origins)

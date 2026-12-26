"""Directed navigation and declaration graphs. Sitemap discovery is a separate layer."""

from collections import defaultdict, deque
from math import fsum


def effective(page):
    return page.get("rendered", page.get("static", {}))


def edges(page, kind):
    return effective(page).get("edges", {}).get(kind, [])


def navigation(pages):
    graph = {}
    for url, page in pages.items():
        if "redirect" in page:
            targets = [page["redirect"]]
        elif "nofollow" in effective(page).get("flags", ()):
            targets = []
        else:
            targets = edges(page, "link")
        graph[url] = sorted(set(targets).intersection(pages))
    return graph


def reachable(graph, seeds):
    distance = {}
    queue = deque((s, 0) for s in seeds)
    while queue:
        node, depth = queue.popleft()
        if node in distance or node not in graph:
            continue
        distance[node] = depth
        queue.extend((child, depth + 1) for child in graph[node])
    return distance


def cycles(graph):
    """Find functional graph cycles once, including a self-redirect."""
    seen = set()
    loops = []
    for node in graph:
        path = {}
        while node in graph and node not in seen:
            if node in path:
                loops.append(sorted(list(path)[path[node] :]))
                break
            path[node] = len(path)
            node = graph[node]
        seen.update(path)
    return sorted(loops)


def canonical_cycles(pages):
    """Iterative Kosaraju pass so a second declaration cannot conceal a cycle."""
    forward = {
        u: [v for v in edges(page, "canonical") if v in pages and v != u]
        for u, page in pages.items()
    }
    reverse = defaultdict(list)
    for u, targets in forward.items():
        for v in targets:
            reverse[v].append(u)
    order, seen = [], set()
    for node in forward:
        stack = [(node, False)]
        while stack:
            u, done = stack.pop()
            if done:
                order.append(u)
            elif u not in seen:
                seen.add(u)
                stack.append((u, True))
                stack.extend((v, False) for v in forward[u])
    seen.clear()
    components = []
    for node in reversed(order):
        if node in seen:
            continue
        component = []
        stack = [node]
        while stack:
            u = stack.pop()
            if u not in seen:
                seen.add(u)
                component.append(u)
                stack.extend(reverse[u])
        if len(component) > 1:
            components.append(sorted(component))
    return sorted(components)


def clusters(pages):
    """Merge all declared canonical associations, retaining competing roots."""
    parents = {}

    def root(node):
        parents.setdefault(node, node)
        while parents[node] != node:
            parents[node] = parents[parents[node]]
            node = parents[node]
        return node

    for url, page in pages.items():
        for dest in edges(page, "canonical"):
            a, b = root(url), root(dest)
            if a != b:
                parents[max(a, b)] = min(a, b)
    members = defaultdict(list)
    for url in sorted(parents):
        members[root(url)].append(url)
    return [group for group in members.values() if len(group) > 1]


def distribution(graph, steps=32):
    """Damped navigation walk with uniform restart and dangling redistribution."""
    n = len(graph)
    if not n:
        return {}
    mass = dict.fromkeys(graph, 1 / n)
    for _ in range(steps):
        floor = (0.15 + 0.85 * fsum(mass[u] for u, links in graph.items() if not links)) / n
        nxt = dict.fromkeys(graph, floor)
        for url, links in graph.items():
            if links:
                share = 0.85 * mass[url] / len(links)
                for dest in links:
                    nxt[dest] += share
        mass = nxt
    return {u: round(m, 12) for u, m in mass.items()}


def dominance(graph, seeds):
    """Immediate dominators with a virtual root and reverse postorder intersections."""
    root = ""
    graph = {**graph, root: [s for s in seeds if s in graph]}
    order, seen = [], set()
    stack = [(root, False)]
    while stack:
        node, finished = stack.pop()
        if finished:
            order.append(node)
        elif node not in seen:
            seen.add(node)
            stack.append((node, True))
            stack.extend((child, False) for child in graph[node])
    order.reverse()
    position = {node: i for i, node in enumerate(order)}
    incoming = defaultdict(list)
    for u in order:
        for v in graph[u]:
            incoming[v].append(u)
    parent = {root: root}
    changed = True
    while changed:
        changed = False
        for v in order[1:]:
            known = [u for u in incoming[v] if u in parent]
            candidate = known[0]
            for u in known[1:]:
                while candidate != u:
                    if position[candidate] > position[u]:
                        candidate = parent[candidate]
                    else:
                        u = parent[u]
            if parent.get(v) != candidate:
                parent[v] = candidate
                changed = True
    return {v: parent[v] or None for v in order[1:]}

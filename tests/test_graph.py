import random
import unittest
from canopy.graph import reachable, distribution, dominance, cycles, canonical_cycles


class Graph(unittest.TestCase):
    def test_cycles(self):
        self.assertEqual(cycles({"a": "b", "b": "c", "c": "b", "d": "d"}), [["b", "c"], ["d"]])

    def test_multi_canonical_cycle(self):
        graph = {"a": ["a", "b", "c"], "b": ["a"], "c": ["d"], "d": ["c"], "e": ["e"]}
        pages = {u: {"static": {"edges": {"canonical": links}}} for u, links in graph.items()}
        self.assertEqual(canonical_cycles(pages), [["a", "b"], ["c", "d"]])

    def test_oracles(self):
        rng = random.Random(935)
        for n in range(1, 25):
            nodes = [str(i) for i in range(n)]
            graph = {u: [v for v in nodes if rng.random() < 0.14] for u in nodes}
            seeds = nodes[:2]
            closure = set(seeds)
            for _ in nodes:
                closure.update(v for u in closure.copy() for v in graph[u])
            self.assertEqual(set(reachable(graph, seeds)), closure)
            parents = dominance(graph, seeds)
            for node in closure:
                ancestors = set()
                parent = parents[node]
                while parent:
                    ancestors.add(parent)
                    parent = parents[parent]
                for removed in closure - {node}:
                    remaining = set(seeds) - {removed}
                    for _ in nodes:
                        remaining.update(
                            v for u in remaining.copy() for v in graph[u] if v != removed
                        )
                    self.assertEqual(removed in ancestors, node not in remaining)
            scores = distribution(graph)
            self.assertAlmostEqual(sum(scores.values()), 1)
            vector = [1 / n] * n
            for _ in range(32):
                vector = [
                    sum(
                        vector[i]
                        * (
                            0.15 / n
                            + 0.85 * (int(v in graph[u]) / len(graph[u]) if graph[u] else 1 / n)
                        )
                        for i, u in enumerate(nodes)
                    )
                    for v in nodes
                ]
            for u, value in zip(nodes, vector):
                self.assertAlmostEqual(scores[u], value, places=10)

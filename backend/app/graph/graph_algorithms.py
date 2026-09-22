"""
Prerequisite-graph algorithms.

These operate on a lightweight in-memory graph representation
(ConceptGraph) so that graph importance, centrality, and propagation logic
can be developed and unit-tested without a live Neo4j instance. The Neo4j
service (app/graph/neo4j_service.py) is a thin adapter that reads/writes
the same shape of data to/from a real Neo4j database; the algorithms here
are the actual "structural reasoning" the spec asks for, and they are
storage-agnostic by design.

Relationship types modelled: PREREQUISITE_OF, RELATED_TO, DEPENDS_ON.
Only PREREQUISITE_OF / DEPENDS_ON participate in propagation and
importance, because RELATED_TO is associative rather than causal.
"""
from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field


PROPAGATING_RELATIONS = {"PREREQUISITE_OF", "DEPENDS_ON"}


@dataclass
class ConceptGraph:
    """
    Directed graph of concepts. An edge (a -> b, "PREREQUISITE_OF") means
    "a is a prerequisite of b", i.e. b structurally depends on a.
    """

    nodes: set[str] = field(default_factory=set)
    # edges[relation][source] = set of targets
    edges: dict[str, dict[str, set[str]]] = field(default_factory=lambda: defaultdict(lambda: defaultdict(set)))

    def add_concept(self, concept_id: str) -> None:
        self.nodes.add(concept_id)

    def add_relation(self, source: str, relation: str, target: str) -> None:
        self.nodes.add(source)
        self.nodes.add(target)
        self.edges[relation][source].add(target)

    def downstream_of(self, concept_id: str, relations: set[str] | None = None) -> set[str]:
        """All concepts that (transitively) depend on `concept_id` via propagating relations."""
        relations = relations or PROPAGATING_RELATIONS
        visited: set[str] = set()
        queue = deque([concept_id])
        while queue:
            current = queue.popleft()
            for rel in relations:
                for target in self.edges.get(rel, {}).get(current, set()):
                    if target not in visited:
                        visited.add(target)
                        queue.append(target)
        return visited

    def upstream_of(self, concept_id: str, relations: set[str] | None = None) -> set[str]:
        """All concepts that `concept_id` transitively depends on."""
        relations = relations or PROPAGATING_RELATIONS
        reverse: dict[str, set[str]] = defaultdict(set)
        for rel in relations:
            for src, targets in self.edges.get(rel, {}).items():
                for t in targets:
                    reverse[t].add(src)
        visited: set[str] = set()
        queue = deque([concept_id])
        while queue:
            current = queue.popleft()
            for src in reverse.get(current, set()):
                if src not in visited:
                    visited.add(src)
                    queue.append(src)
        return visited

    def direct_neighbours(self, concept_id: str) -> dict[str, list[str]]:
        result: dict[str, list[str]] = {}
        for rel, adj in self.edges.items():
            targets = sorted(adj.get(concept_id, set()))
            if targets:
                result[rel] = targets
        return result


def graph_importance(graph: ConceptGraph, concept_id: str) -> float:
    """
    Structural importance score in [0, 1] for a concept, combining:

      - out-degree centrality on propagating edges (how many things
        directly depend on it)
      - the size of its full downstream closure (how much of the
        curriculum is ultimately affected if this concept is wrong)

    importance = 0.5 * norm(direct_out_degree) + 0.5 * norm(downstream_closure_size)

    Both terms are normalised against the graph's own maximum so the
    score is meaningfully comparable across concepts within one course,
    without requiring a fixed absolute scale.
    """
    if concept_id not in graph.nodes or len(graph.nodes) <= 1:
        return 0.0

    out_degree = sum(
        len(graph.edges.get(rel, {}).get(concept_id, set())) for rel in PROPAGATING_RELATIONS
    )
    downstream_size = len(graph.downstream_of(concept_id))

    max_out_degree = max(
        (
            sum(len(graph.edges.get(rel, {}).get(n, set())) for rel in PROPAGATING_RELATIONS)
            for n in graph.nodes
        ),
        default=1,
    ) or 1
    max_downstream = max(len(graph.nodes) - 1, 1)

    norm_out = out_degree / max_out_degree if max_out_degree else 0.0
    norm_downstream = downstream_size / max_downstream if max_downstream else 0.0

    return max(0.0, min(1.0, 0.5 * norm_out + 0.5 * norm_downstream))


@dataclass
class PropagationEffect:
    concept_id: str
    relation_path: list[str]
    decay_applied: float


def propagate_evidence_effect(
    graph: ConceptGraph,
    source_concept: str,
    max_hops: int = 2,
    decay_per_hop: float = 0.5,
) -> list[PropagationEffect]:
    """
    Deterministic, explainable propagation of a mastery/confidence update.

    When a concept receives new evidence, its prerequisite/downstream
    neighbours (NOT the entire graph) may be affected, because a
    prerequisite relationship implies partial evidential dependency: if a
    learner just demonstrated they understand Bayes Theorem, that is weak
    positive evidence about Naive Bayes too (since Bayes is a
    prerequisite), but it should NOT be treated as equally strong as
    direct evidence about Naive Bayes itself. We therefore:

      1. Only follow PREREQUISITE_OF / DEPENDS_ON edges (structural,
         causal relations -- not RELATED_TO, which is merely associative).
      2. Limit propagation to `max_hops` to avoid the "blindly update
         every node in the graph" failure mode explicitly disallowed by
         the spec.
      3. Apply a per-hop decay (default 0.5, i.e. each additional hop
         away halves the effective evidence weight) so distant concepts
         are only very weakly nudged.

    Returns a list of PropagationEffect describing exactly which concepts
    were touched, via which relation path, and with what decayed weight
    -- this list IS the explanation shown to the user ("Naive Bayes was
    nudged because it directly depends on Bayes Theorem").
    """
    effects: list[PropagationEffect] = []
    # BFS over downstream direction only: evidence about a prerequisite is
    # informative about what depends on it, not the reverse.
    frontier = [(source_concept, [], 1.0)]
    visited = {source_concept}
    hop = 0
    while frontier and hop < max_hops:
        next_frontier = []
        for concept_id, path, weight in frontier:
            for rel in PROPAGATING_RELATIONS:
                for target in graph.edges.get(rel, {}).get(concept_id, set()):
                    if target in visited:
                        continue
                    visited.add(target)
                    new_weight = weight * decay_per_hop
                    new_path = path + [rel]
                    effects.append(PropagationEffect(target, new_path, new_weight))
                    next_frontier.append((target, new_path, new_weight))
        frontier = next_frontier
        hop += 1
    return effects

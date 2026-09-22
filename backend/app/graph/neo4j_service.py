"""
Neo4j adapter.

Reads/writes the same shape of data that app.graph.graph_algorithms.ConceptGraph
operates on, so all structural reasoning (importance, propagation) is
implemented once, storage-agnostically, and simply fed from whichever
source is live. This class is a thin persistence layer; it intentionally
contains no graph algorithms of its own.
"""
from __future__ import annotations

from app.graph.graph_algorithms import ConceptGraph


class Neo4jUnavailableError(Exception):
    pass


class Neo4jGraphService:
    def __init__(self, uri: str, user: str, password: str):
        try:
            from neo4j import GraphDatabase
        except ImportError as exc:
            raise Neo4jUnavailableError(
                "neo4j driver is not installed. Run `pip install neo4j` (see backend/requirements.txt)."
            ) from exc
        try:
            self._driver = GraphDatabase.driver(uri, auth=(user, password))
            self._driver.verify_connectivity()
        except Exception as exc:
            raise Neo4jUnavailableError(f"Could not connect to Neo4j at {uri}: {exc}") from exc

    def close(self) -> None:
        self._driver.close()

    def ensure_constraints(self) -> None:
        with self._driver.session() as session:
            session.run("CREATE CONSTRAINT concept_id_unique IF NOT EXISTS FOR (c:Concept) REQUIRE c.id IS UNIQUE")
            session.run("CREATE CONSTRAINT resource_id_unique IF NOT EXISTS FOR (r:Resource) REQUIRE r.id IS UNIQUE")

    def upsert_concept(self, concept_id: str, name: str, course_id: str) -> None:
        with self._driver.session() as session:
            session.run(
                "MERGE (c:Concept {id: $id}) SET c.name = $name, c.course_id = $course_id",
                id=concept_id, name=name, course_id=course_id,
            )

    def upsert_relation(self, source_id: str, relation: str, target_id: str) -> None:
        if relation not in {"PREREQUISITE_OF", "RELATED_TO", "DEPENDS_ON", "COVERED_BY", "EVIDENCE_FOR", "TESTS", "RECOMMENDED_BEFORE"}:
            raise ValueError(f"Unsupported relation type: {relation}")
        with self._driver.session() as session:
            session.run(
                f"""
                MATCH (a:Concept {{id: $source_id}}), (b:Concept {{id: $target_id}})
                MERGE (a)-[:{relation}]->(b)
                """,
                source_id=source_id, target_id=target_id,
            )

    def fetch_course_graph(self, course_id: str) -> ConceptGraph:
        """Load an entire course's concept graph into the storage-agnostic ConceptGraph representation."""
        graph = ConceptGraph()
        with self._driver.session() as session:
            nodes = session.run("MATCH (c:Concept {course_id: $course_id}) RETURN c.id AS id", course_id=course_id)
            for record in nodes:
                graph.add_concept(record["id"])

            rels = session.run(
                """
                MATCH (a:Concept {course_id: $course_id})-[r]->(b:Concept {course_id: $course_id})
                RETURN a.id AS source, type(r) AS relation, b.id AS target
                """,
                course_id=course_id,
            )
            for record in rels:
                graph.add_relation(record["source"], record["relation"], record["target"])
        return graph

    def neighbourhood(self, concept_id: str, hops: int = 1) -> dict:
        with self._driver.session() as session:
            result = session.run(
                f"""
                MATCH (c:Concept {{id: $id}})-[r*1..{hops}]-(n:Concept)
                RETURN DISTINCT n.id AS id, n.name AS name
                """,
                id=concept_id,
            )
            return {"neighbours": [{"id": r["id"], "name": r["name"]} for r in result]}

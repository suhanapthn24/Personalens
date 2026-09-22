// Run once against a fresh Neo4j instance (the seed script executes this
// automatically -- see scripts/seed/seed_demo_data.py).
CREATE CONSTRAINT concept_id_unique IF NOT EXISTS FOR (c:Concept) REQUIRE c.id IS UNIQUE;
CREATE CONSTRAINT resource_id_unique IF NOT EXISTS FOR (r:Resource) REQUIRE r.id IS UNIQUE;
CREATE CONSTRAINT assessment_item_id_unique IF NOT EXISTS FOR (a:AssessmentItem) REQUIRE a.id IS UNIQUE;
CREATE INDEX concept_course_idx IF NOT EXISTS FOR (c:Concept) ON (c.course_id);

export interface ConceptState {
  concept_id: string;
  mastery: number;
  confidence: number;
  uncertainty: number;
  reasons: string[];
  alpha: number;
  beta: number;
  evidence_count: number;
  last_validated_at: string | null;
}

export interface ConceptSummary {
  id: string;
  name: string;
  mastery: number;
  confidence: number;
  uncertainty: number;
  evidence_count: number;
  last_validated_at: string | null;
}

export interface Recommendation {
  concept_id: string;
  action: string;
  priority: number;
  predicted_risk: number;
  reasons: string[];
}

export interface Probe {
  probe_id: string;
  concept_id: string;
  question: string;
  options: string[] | null;
  difficulty: number;
  probe_score: number;
  reasons: string[];
}

export interface ProbeSubmitResult {
  correct: boolean;
  before: ConceptState;
  after: ConceptState;
  propagated_effects: { concept_id: string; relation_path: string[]; weight: number }[];
}

export interface GraphNeighbourhood {
  concept_id: string;
  prerequisites: string[];
  downstream: string[];
  importance: number;
}

export interface CourseGraphNode {
  id: string;
  name: string;
  mastery: number;
  confidence: number;
  uncertainty: number;
  importance: number;
}

export interface CourseGraphEdge {
  source: string;
  target: string;
  relation: string;
}

export interface CourseGraph {
  nodes: CourseGraphNode[];
  edges: CourseGraphEdge[];
}

export interface ChatSource {
  filename: string;
  page_or_slide: number | null;
  snippet: string;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  sources?: ChatSource[];
}

export interface DocumentSummary {
  document_id: string;
  filename: string;
  status: string;
  chunk_count: number;
  uploaded_at: string | null;
}

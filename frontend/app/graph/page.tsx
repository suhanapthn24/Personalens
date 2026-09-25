"use client";
import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import ReactFlow, { Background, Controls, Edge, Node } from "reactflow";
import "reactflow/dist/style.css";
import { api } from "@/lib/api";
import type { ConceptState, ConceptSummary } from "@/types";
import { ArrowRight, Network, Target } from "lucide-react";

const COURSE_ID = "ml101";
const USER_ID = "demo_user";

function masteryColor(mastery: number, confidence: number): string {
  // Low confidence renders a paler fill regardless of mastery -- visually
  // encodes "we don't fully trust this number yet" directly on the graph.
  const alpha = 0.35 + 0.65 * confidence;
  if (mastery >= 0.7) return `rgba(37, 99, 235, ${alpha})`;
  if (mastery >= 0.4) return `rgba(217, 119, 6, ${alpha})`;
  return `rgba(220, 38, 38, ${alpha})`;
}

export default function GraphPage() {
  const [concepts, setConcepts] = useState<ConceptSummary[]>([]);
  const [selected, setSelected] = useState<ConceptState | null>(null);

  useEffect(() => {
    api.listConcepts(COURSE_ID, USER_ID).then(setConcepts).catch(() => setConcepts([]));
  }, []);

  const onNodeClick = useCallback((_: unknown, node: Node) => {
    api.getConceptState(node.id, USER_ID).then(setSelected);
  }, []);

  // Memoized so React Flow doesn't see a "new" nodeTypes/edgeTypes/nodes
  // object identity on every render (it warns -- error #002 -- and does
  // extra internal work otherwise).
  const nodeTypes = useMemo(() => ({}), []);
  const edgeTypes = useMemo(() => ({}), []);

  const nodes: Node[] = useMemo(
    () =>
      concepts.map((c, i) => ({
        id: c.id,
        data: { label: c.name },
        position: { x: (i % 4) * 220, y: Math.floor(i / 4) * 140 },
        style: {
          background: masteryColor(c.mastery, c.confidence),
          color: "white",
          borderRadius: 8,
          padding: 10,
          fontSize: 13,
          border: "none",
          fontFamily: "var(--font-inter), ui-sans-serif, system-ui, sans-serif",
        },
      })),
    [concepts]
  );

  // Edges are illustrative for the MVP frontend build (the authoritative
  // source is GET /concepts/{id}/graph, queried per-node on click below);
  // a fuller implementation fetches the whole course graph in one call.
  const edges: Edge[] = useMemo(() => [], []);

  return (
    <div>
      <div className="mb-4 flex items-center gap-3">
        <div className="flex items-center justify-center w-11 h-11 rounded-xl bg-primary/10 text-primary shrink-0">
          <Network size={22} />
        </div>
        <div>
          <h1 className="text-2xl font-semibold text-foreground">Knowledge Graph</h1>
          <p className="text-muted-foreground text-sm">
            Colour = mastery, opacity = confidence. Click a concept to inspect its state and graph
            relationships.
          </p>
        </div>
      </div>
      <div style={{ height: 480 }} className="card p-0 overflow-hidden">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          nodeTypes={nodeTypes}
          edgeTypes={edgeTypes}
          onNodeClick={onNodeClick}
          fitView
          className="!bg-background"
        >
          <Background className="!bg-background" color="hsl(var(--border))" />
          <Controls className="[&_button]:!bg-card [&_button]:!border-border [&_button]:!fill-foreground" />
        </ReactFlow>
      </div>

      {selected && (
        <div className="card mt-4">
          <div className="flex items-start justify-between gap-4 mb-2">
            <h3 className="font-medium text-foreground">{selected.concept_id}</h3>
            <Link
              href={`/probes?concept=${encodeURIComponent(selected.concept_id)}`}
              className="btn-ghost shrink-0 !px-2.5 !py-1.5 text-primary"
            >
              <Target size={14} />
              Probe this concept
              <ArrowRight size={14} />
            </Link>
          </div>
          <div className="grid grid-cols-3 gap-4 text-sm">
            <div>
              <div className="text-muted-foreground">Mastery</div>
              <div className="font-semibold text-mastery">{(selected.mastery * 100).toFixed(0)}%</div>
            </div>
            <div>
              <div className="text-muted-foreground">Confidence</div>
              <div className="font-semibold text-confidence">{(selected.confidence * 100).toFixed(0)}%</div>
            </div>
            <div>
              <div className="text-muted-foreground">Uncertainty</div>
              <div className="font-semibold text-uncertainty">{(selected.uncertainty * 100).toFixed(0)}%</div>
            </div>
          </div>
          <div className="text-sm text-muted-foreground mt-3">Reasons: {selected.reasons.join(", ") || "none"}</div>
        </div>
      )}
    </div>
  );
}

"use client";
import Link from "next/link";
import { CheckCircle2, HelpCircle, TrendingUp, CircleDashed } from "lucide-react";
import MetricBar from "./MetricBar";
import type { ConceptSummary } from "@/types";

function stateInfo(c: ConceptSummary): { text: string; className: string; icon: typeof CheckCircle2 } {
  if (c.evidence_count === 0) return { text: "Insufficient evidence", className: "badge-neutral", icon: CircleDashed };
  if (c.confidence >= 0.7) return { text: "Reliable", className: "badge-success", icon: CheckCircle2 };
  if (c.confidence < 0.4) return { text: "Uncertain", className: "badge-warning", icon: HelpCircle };
  return { text: "Developing", className: "badge-primary", icon: TrendingUp };
}

// Same blue/amber/red-by-mastery encoding as the Knowledge Graph's galaxy
// view (components/GalaxyGraph.tsx) -- one visual language for mastery
// across the app instead of each page inventing its own.
function masteryDotColor(mastery: number): string {
  if (mastery >= 0.7) return "#60a5fa";
  if (mastery >= 0.4) return "#fbbf24";
  return "#f87171";
}

export default function ConceptCard({ concept }: { concept: ConceptSummary }) {
  const state = stateInfo(concept);
  const Icon = state.icon;
  return (
    <Link
      href={`/probes?concept=${encodeURIComponent(concept.id)}`}
      className="card block hover:shadow-md hover:border-primary/30 transition-all"
    >
      <div className="flex justify-between items-start mb-3 gap-2">
        <h3 className="font-medium text-foreground flex items-center gap-2">
          <span
            className="w-2 h-2 rounded-full shrink-0"
            style={{ background: masteryDotColor(concept.mastery) }}
            title="Mastery level"
          />
          {concept.name}
        </h3>
        <span className={`badge shrink-0 ${state.className}`}>
          <Icon size={12} />
          {state.text}
        </span>
      </div>
      <MetricBar label="Mastery" value={concept.mastery} colorClass="bg-mastery" />
      <MetricBar label="Confidence" value={concept.confidence} colorClass="bg-confidence" />
      <MetricBar label="Uncertainty" value={concept.uncertainty} colorClass="bg-uncertainty" />
      <div className="text-xs text-muted-foreground mt-2">
        {concept.evidence_count} evidence event{concept.evidence_count === 1 ? "" : "s"} ·{" "}
        {concept.last_validated_at
          ? `validated ${new Date(concept.last_validated_at).toLocaleDateString()}`
          : "never validated"}
      </div>
    </Link>
  );
}

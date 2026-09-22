"use client";
import Link from "next/link";
import MetricBar from "./MetricBar";
import type { ConceptSummary } from "@/types";

function stateLabel(c: ConceptSummary): { text: string; className: string } {
  if (c.evidence_count === 0) return { text: "Insufficient evidence", className: "bg-slate-100 text-slate-600" };
  if (c.confidence >= 0.7) return { text: "Reliable", className: "bg-emerald-100 text-emerald-700" };
  if (c.confidence < 0.4) return { text: "Uncertain", className: "bg-amber-100 text-amber-700" };
  return { text: "Developing", className: "bg-blue-100 text-blue-700" };
}

export default function ConceptCard({ concept }: { concept: ConceptSummary }) {
  const state = stateLabel(concept);
  return (
    <Link href={`/probes?concept=${concept.id}`} className="card block hover:shadow-md transition-shadow">
      <div className="flex justify-between items-start mb-3">
        <h3 className="font-medium text-slate-900">{concept.name}</h3>
        <span className={`badge ${state.className}`}>{state.text}</span>
      </div>
      <MetricBar label="Mastery" value={concept.mastery} colorClass="bg-mastery" />
      <MetricBar label="Confidence" value={concept.confidence} colorClass="bg-confidence" />
      <MetricBar label="Uncertainty" value={concept.uncertainty} colorClass="bg-uncertainty" />
      <div className="text-xs text-slate-500 mt-2">
        {concept.evidence_count} evidence event{concept.evidence_count === 1 ? "" : "s"} ·{" "}
        {concept.last_validated_at
          ? `validated ${new Date(concept.last_validated_at).toLocaleDateString()}`
          : "never validated"}
      </div>
    </Link>
  );
}

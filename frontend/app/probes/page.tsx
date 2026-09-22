"use client";
import { useState } from "react";
import { api } from "@/lib/api";
import MetricBar from "@/components/MetricBar";
import type { Probe, ProbeSubmitResult } from "@/types";

const COURSE_ID = "ml101";
const USER_ID = "demo_user";

export default function ProbesPage() {
  const [probe, setProbe] = useState<Probe | null>(null);
  const [answer, setAnswer] = useState("");
  const [result, setResult] = useState<ProbeSubmitResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function loadNextProbe() {
    setLoading(true);
    setError(null);
    setResult(null);
    setAnswer("");
    try {
      const p = await api.getNextProbe(COURSE_ID, USER_ID);
      setProbe(p);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  async function submit() {
    if (!probe) return;
    setLoading(true);
    try {
      const r = await api.submitProbe(probe.probe_id, USER_ID, answer);
      setResult(r);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="max-w-2xl">
      <h1 className="text-2xl font-semibold mb-2">Active Probe</h1>
      <p className="text-slate-600 mb-6">
        PersonaLens deterministically selects the concept where reducing uncertainty matters
        most — the LLM is only used to word the question, never to choose it.
      </p>

      {!probe && (
        <button
          onClick={loadNextProbe}
          disabled={loading}
          className="bg-blue-600 text-white px-4 py-2 rounded-md font-medium hover:bg-blue-700 disabled:opacity-50"
        >
          {loading ? "Selecting…" : "Get next diagnostic question"}
        </button>
      )}

      {error && <div className="card border-red-200 bg-red-50 text-red-700 mt-4">{error}</div>}

      {probe && !result && (
        <div className="card mt-4">
          <div className="text-xs uppercase tracking-wide text-slate-500 mb-1">
            Concept: {probe.concept_id}
          </div>
          <div className="text-sm text-amber-700 bg-amber-50 rounded-md px-3 py-2 mb-4">
            Why PersonaLens is uncertain: {probe.reasons.join(", ") || "general low confidence"}
          </div>
          <p className="font-medium mb-3">{probe.question}</p>
          {probe.options ? (
            <div className="space-y-2 mb-4">
              {probe.options.map((opt) => (
                <label key={opt} className="flex items-center gap-2">
                  <input type="radio" name="answer" value={opt} onChange={(e) => setAnswer(e.target.value)} />
                  {opt}
                </label>
              ))}
            </div>
          ) : (
            <textarea
              className="w-full border border-slate-300 rounded-md p-2 mb-4"
              rows={3}
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
              placeholder="Type your answer…"
            />
          )}
          <button
            onClick={submit}
            disabled={loading || !answer}
            className="bg-blue-600 text-white px-4 py-2 rounded-md font-medium hover:bg-blue-700 disabled:opacity-50"
          >
            Submit answer
          </button>
        </div>
      )}

      {result && (
        <div className="card mt-4">
          <div
            className={`badge mb-4 inline-block ${
              result.correct ? "bg-emerald-100 text-emerald-700" : "bg-red-100 text-red-700"
            }`}
          >
            {result.correct ? "Correct" : "Incorrect"}
          </div>

          <div className="grid grid-cols-2 gap-6">
            <div>
              <h4 className="text-sm font-semibold text-slate-500 mb-2">BEFORE</h4>
              <MetricBar label="Mastery" value={result.before.mastery} colorClass="bg-mastery" />
              <MetricBar label="Confidence" value={result.before.confidence} colorClass="bg-confidence" />
              <MetricBar label="Uncertainty" value={result.before.uncertainty} colorClass="bg-uncertainty" />
            </div>
            <div>
              <h4 className="text-sm font-semibold text-slate-500 mb-2">AFTER</h4>
              <MetricBar label="Mastery" value={result.after.mastery} colorClass="bg-mastery" />
              <MetricBar label="Confidence" value={result.after.confidence} colorClass="bg-confidence" />
              <MetricBar label="Uncertainty" value={result.after.uncertainty} colorClass="bg-uncertainty" />
            </div>
          </div>

          {result.propagated_effects.length > 0 && (
            <div className="mt-4 text-sm text-slate-600">
              <span className="font-medium">Graph propagation:</span>{" "}
              {result.propagated_effects
                .map((e) => `${e.concept_id} (via ${e.relation_path.join(" → ")}, weight ${e.weight.toFixed(2)})`)
                .join("; ")}
            </div>
          )}

          <button onClick={loadNextProbe} className="mt-4 text-blue-600 font-medium text-sm">
            Get another probe →
          </button>
        </div>
      )}
    </div>
  );
}

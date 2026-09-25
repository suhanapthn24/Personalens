"use client";
import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import MetricBar from "@/components/MetricBar";
import type { Probe, ProbeSubmitResult } from "@/types";
import { AlertTriangle, ArrowRight, CheckCircle2, Target, XCircle } from "lucide-react";

const COURSE_ID = "ml101";
const USER_ID = "demo_user";

function ProbesPageInner() {
  const requestedConcept = useSearchParams().get("concept");
  const [probe, setProbe] = useState<Probe | null>(null);
  const [answer, setAnswer] = useState("");
  const [result, setResult] = useState<ProbeSubmitResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function loadNextProbe(conceptId?: string | null) {
    setLoading(true);
    setError(null);
    setResult(null);
    setAnswer("");
    try {
      const p = await api.getNextProbe(COURSE_ID, USER_ID, conceptId || undefined);
      setProbe(p);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  // A deep link from the Dashboard/Knowledge Graph ("probe this concept")
  // targets a specific concept on first load only -- once answered, "get
  // another probe" reverts to the normal deterministic course-wide pick.
  // The only state update happens inside the .then/.catch callbacks (async
  // relative to the effect body), not synchronously in the effect itself.
  useEffect(() => {
    if (!requestedConcept) return;
    api
      .getNextProbe(COURSE_ID, USER_ID, requestedConcept)
      .then(setProbe)
      .catch((e) => setError(e.message));
  }, [requestedConcept]);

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
      <div className="mb-6 flex items-center gap-3">
        <div className="flex items-center justify-center w-11 h-11 rounded-xl bg-primary/10 text-primary shrink-0">
          <Target size={22} />
        </div>
        <div>
          <h1 className="text-2xl font-semibold text-foreground">Active Probe</h1>
          <p className="text-muted-foreground mt-1 text-sm">
            PersonaLens deterministically selects the concept where reducing uncertainty matters
            most — the LLM is only used to word the question, never to choose it.
          </p>
        </div>
      </div>

      {!probe && !requestedConcept && (
        <button onClick={() => loadNextProbe()} disabled={loading} className="btn-primary">
          {loading ? "Selecting…" : "Get next diagnostic question"}
        </button>
      )}

      {!probe && requestedConcept && !error && (
        <div className="text-muted-foreground text-sm">Loading your requested concept…</div>
      )}

      {error && (
        <div className="alert mt-4">
          <AlertTriangle size={18} className="shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {probe && !result && (
        <div className="card mt-4">
          <div className="text-xs uppercase tracking-wide text-muted-foreground mb-1">
            Concept: {probe.concept_id}
          </div>
          {requestedConcept === probe.concept_id ? (
            <div className="text-sm text-primary bg-primary/10 rounded-md px-3 py-2 mb-4">
              You picked this concept to practice — selection wasn&apos;t left to the uncertainty engine this time.
            </div>
          ) : (
            <div className="text-sm text-warning bg-warning/10 rounded-md px-3 py-2 mb-4">
              Why PersonaLens is uncertain: {probe.reasons.join(", ") || "general low confidence"}
            </div>
          )}
          <p className="font-medium mb-3 text-foreground">{probe.question}</p>
          {probe.options ? (
            <div className="space-y-2 mb-4">
              {probe.options.map((opt) => (
                <label
                  key={opt}
                  className="flex items-center gap-2 rounded-md border border-border px-3 py-2 cursor-pointer hover:bg-muted transition-colors has-[:checked]:border-primary has-[:checked]:bg-primary/5"
                >
                  <input type="radio" name="answer" value={opt} onChange={(e) => setAnswer(e.target.value)} />
                  <span className="text-foreground">{opt}</span>
                </label>
              ))}
            </div>
          ) : (
            <textarea
              className="field mb-4"
              rows={3}
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
              placeholder="Type your answer…"
            />
          )}
          <button onClick={submit} disabled={loading || !answer} className="btn-primary">
            Submit answer
          </button>
        </div>
      )}

      {result && (
        <div className="card mt-4">
          <div className={`badge mb-4 ${result.correct ? "badge-success" : "badge-danger"}`}>
            {result.correct ? <CheckCircle2 size={13} /> : <XCircle size={13} />}
            {result.correct ? "Correct" : "Incorrect"}
          </div>

          <div className="grid grid-cols-2 gap-6">
            <div>
              <h4 className="text-sm font-semibold text-muted-foreground mb-2">BEFORE</h4>
              <MetricBar label="Mastery" value={result.before.mastery} colorClass="bg-mastery" />
              <MetricBar label="Confidence" value={result.before.confidence} colorClass="bg-confidence" />
              <MetricBar label="Uncertainty" value={result.before.uncertainty} colorClass="bg-uncertainty" />
            </div>
            <div>
              <h4 className="text-sm font-semibold text-muted-foreground mb-2">AFTER</h4>
              <MetricBar label="Mastery" value={result.after.mastery} colorClass="bg-mastery" />
              <MetricBar label="Confidence" value={result.after.confidence} colorClass="bg-confidence" />
              <MetricBar label="Uncertainty" value={result.after.uncertainty} colorClass="bg-uncertainty" />
            </div>
          </div>

          {result.propagated_effects.length > 0 && (
            <div className="mt-4 text-sm text-muted-foreground">
              <span className="font-medium text-foreground">Graph propagation:</span>{" "}
              {result.propagated_effects
                .map((e) => `${e.concept_id} (via ${e.relation_path.join(" → ")}, weight ${e.weight.toFixed(2)})`)
                .join("; ")}
            </div>
          )}

          <button onClick={() => loadNextProbe()} className="btn-ghost mt-4 !px-0 text-primary hover:!bg-transparent">
            Get another probe <ArrowRight size={15} />
          </button>
        </div>
      )}
    </div>
  );
}

export default function ProbesPage() {
  return (
    <Suspense fallback={null}>
      <ProbesPageInner />
    </Suspense>
  );
}

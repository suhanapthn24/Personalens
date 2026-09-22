"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Recommendation } from "@/types";

const COURSE_ID = "ml101";
const USER_ID = "demo_user";

export default function RecommendationsPage() {
  const [recs, setRecs] = useState<Recommendation[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getRecommendations(COURSE_ID, USER_ID).then(setRecs).catch((e) => setError(e.message));
  }, []);

  return (
    <div>
      <h1 className="text-2xl font-semibold mb-2">Recommendations</h1>
      <p className="text-slate-600 mb-6">
        Ranked entirely in deterministic application code from mastery, confidence, uncertainty,
        graph importance, and evidence quality — never by asking the LLM to decide.
      </p>
      {error && <div className="card border-red-200 bg-red-50 text-red-700">{error}</div>}
      <div className="space-y-3">
        {recs?.map((r, i) => (
          <div key={r.concept_id} className="card flex items-start justify-between">
            <div>
              <div className="text-xs text-slate-400 mb-1">#{i + 1}</div>
              <div className="font-medium">{r.action}</div>
              <div className="text-sm text-slate-600 mt-1">{r.reasons.join(" · ")}</div>
            </div>
            <div className="text-right shrink-0 ml-4">
              <div className="text-xs text-slate-500">priority</div>
              <div className="font-semibold text-blue-700">{r.priority.toFixed(2)}</div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

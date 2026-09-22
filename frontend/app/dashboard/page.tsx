"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import ConceptCard from "@/components/ConceptCard";
import type { ConceptSummary } from "@/types";

// MVP: a single demo course/user. A production build would derive these
// from an auth session; kept explicit and visible here for a capstone demo.
const COURSE_ID = "ml101";
const USER_ID = "demo_user";

export default function DashboardPage() {
  const [concepts, setConcepts] = useState<ConceptSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listConcepts(COURSE_ID, USER_ID)
      .then(setConcepts)
      .catch((e) => setError(e.message));
  }, []);

  return (
    <div>
      <div className="mb-6">
        <h1 className="text-2xl font-semibold text-slate-900">Your Learning Digital Twin</h1>
        <p className="text-slate-600 mt-1">
          This is not a memory of what you&apos;ve read — it is a probabilistic model of what
          PersonaLens believes you know, and how sure it is about that belief.
        </p>
      </div>

      {error && (
        <div className="card border-red-200 bg-red-50 text-red-700 mb-4">
          Could not reach the backend at NEXT_PUBLIC_API_BASE_URL ({error}). Make sure the
          FastAPI server is running and demo data has been seeded (see README &quot;How to run&quot;).
        </div>
      )}

      {!error && concepts === null && <p className="text-slate-500">Loading learner state…</p>}

      {concepts && concepts.length === 0 && (
        <div className="card text-slate-600">
          No concepts yet for this course. Go to <b>Upload</b> to add course material, or run the
          demo seed script (<code>scripts/seed/seed_demo_data.py</code>).
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {concepts?.map((c) => (
          <ConceptCard key={c.id} concept={c} />
        ))}
      </div>
    </div>
  );
}

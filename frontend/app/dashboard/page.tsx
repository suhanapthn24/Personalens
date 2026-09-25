"use client";
import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import ConceptCard from "@/components/ConceptCard";
import MetricBar from "@/components/MetricBar";
import type { ConceptSummary, Recommendation } from "@/types";
import { AlertTriangle, ArrowRight, BookOpen, Gauge, ListChecks, Sparkles } from "lucide-react";

// MVP: a single demo course/user. A production build would derive these
// from an auth session; kept explicit and visible here for a capstone demo.
const COURSE_ID = "ml101";
const USER_ID = "demo_user";

type SortMode = "weakest" | "uncertain" | "name";

function StatTile({
  label,
  value,
  icon: Icon,
  accentClass,
}: {
  label: string;
  value: string;
  icon: typeof Gauge;
  accentClass: string;
}) {
  return (
    <div className="card flex items-center gap-4">
      <div className={`flex items-center justify-center w-10 h-10 rounded-lg shrink-0 bg-muted ${accentClass}`}>
        <Icon size={20} />
      </div>
      <div>
        <div className="text-xs text-muted-foreground mb-0.5">{label}</div>
        <div className="text-2xl font-semibold text-foreground">{value}</div>
      </div>
    </div>
  );
}

function DashboardSkeleton() {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      {Array.from({ length: 6 }).map((_, i) => (
        <div key={i} className="card space-y-3">
          <div className="skeleton h-4 w-2/3" />
          <div className="skeleton h-2 w-full" />
          <div className="skeleton h-2 w-full" />
          <div className="skeleton h-2 w-full" />
        </div>
      ))}
    </div>
  );
}

function RecommendationsSkeleton() {
  return (
    <div className="space-y-2 mb-8">
      {Array.from({ length: 3 }).map((_, i) => (
        <div key={i} className="card space-y-2">
          <div className="skeleton h-4 w-1/2" />
          <div className="skeleton h-2 w-40" />
        </div>
      ))}
    </div>
  );
}

export default function DashboardPage() {
  const [concepts, setConcepts] = useState<ConceptSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [recs, setRecs] = useState<Recommendation[] | null>(null);
  const [sortMode, setSortMode] = useState<SortMode>("weakest");

  useEffect(() => {
    api
      .listConcepts(COURSE_ID, USER_ID)
      .then(setConcepts)
      .catch((e) => setError(e.message));
    api.getRecommendations(COURSE_ID, USER_ID).then(setRecs).catch(() => setRecs([]));
  }, []);

  const conceptNameById = useMemo(() => {
    const map = new Map<string, string>();
    concepts?.forEach((c) => map.set(c.id, c.name));
    return map;
  }, [concepts]);

  const stats = useMemo(() => {
    if (!concepts || concepts.length === 0) return null;
    const avgMastery = concepts.reduce((sum, c) => sum + c.mastery, 0) / concepts.length;
    const needsAttention = concepts.filter((c) => c.evidence_count === 0 || c.confidence < 0.4).length;
    return { avgMastery, needsAttention };
  }, [concepts]);

  const sorted = useMemo(() => {
    if (!concepts) return concepts;
    const copy = [...concepts];
    if (sortMode === "weakest") copy.sort((a, b) => a.mastery - b.mastery);
    else if (sortMode === "uncertain") copy.sort((a, b) => b.uncertainty - a.uncertainty);
    else copy.sort((a, b) => a.name.localeCompare(b.name));
    return copy;
  }, [concepts, sortMode]);

  return (
    <div>
      <div className="mb-6 flex items-center gap-3">
        <div className="flex items-center justify-center w-11 h-11 rounded-xl bg-primary/10 text-primary shrink-0">
          <Sparkles size={22} />
        </div>
        <div>
          <h1 className="text-2xl font-semibold text-foreground">Your Learning Digital Twin</h1>
          <p className="text-muted-foreground mt-1 text-sm">
            This is not a memory of what you&apos;ve read — it is a probabilistic model of what
            PersonaLens believes you know, and how sure it is about that belief.
          </p>
        </div>
      </div>

      {error && (
        <div className="alert mb-4">
          <AlertTriangle size={18} className="shrink-0 mt-0.5" />
          <span>
            Could not reach the backend at NEXT_PUBLIC_API_BASE_URL ({error}). Make sure the FastAPI
            server is running and demo data has been seeded (see README &quot;How to run&quot;).
          </span>
        </div>
      )}

      {!error && concepts === null && <DashboardSkeleton />}

      {concepts && concepts.length === 0 && (
        <div className="card text-muted-foreground">
          No concepts yet for this course. Go to{" "}
          <Link href="/materials" className="text-primary hover:underline">
            Materials
          </Link>{" "}
          to add course content, or run the demo seed script (
          <code>scripts/seed/seed_demo_data.py</code>).
        </div>
      )}

      {stats && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-6">
          <StatTile label="Concepts tracked" value={String(concepts!.length)} icon={BookOpen} accentClass="text-foreground" />
          <StatTile
            label="Average mastery"
            value={`${Math.round(stats.avgMastery * 100)}%`}
            icon={Gauge}
            accentClass="text-mastery"
          />
          <StatTile
            label="Needing attention"
            value={String(stats.needsAttention)}
            icon={AlertTriangle}
            accentClass={stats.needsAttention > 0 ? "text-warning" : "text-success"}
          />
        </div>
      )}

      {recs === null && <RecommendationsSkeleton />}

      {recs && recs.length > 0 && (
        <div className="mb-8">
          <div className="flex items-center gap-2 mb-3">
            <ListChecks size={16} className="text-muted-foreground" />
            <h2 className="text-sm font-medium text-foreground">Recommended next steps</h2>
            <span className="text-xs text-muted-foreground">
              — ranked deterministically from mastery, confidence, uncertainty & graph importance
            </span>
          </div>
          <div className="space-y-2">
            {recs.slice(0, 3).map((r, i) => (
              <div key={r.concept_id} className="card">
                <div className="flex items-start justify-between gap-4">
                  <div className="min-w-0">
                    <div className="text-xs text-muted-foreground mb-1">
                      #{i + 1} · {conceptNameById.get(r.concept_id) || r.concept_id}
                    </div>
                    <div className="font-medium text-foreground">{r.action}</div>
                    <div className="text-sm text-muted-foreground mt-1">{r.reasons.join(" · ")}</div>
                  </div>
                  <Link
                    href={`/probes?concept=${encodeURIComponent(r.concept_id)}`}
                    className="btn-ghost shrink-0 !px-2.5 !py-1.5 text-primary"
                  >
                    Probe this
                    <ArrowRight size={14} />
                  </Link>
                </div>
                <div className="mt-3 max-w-xs">
                  <MetricBar label="Predicted risk if not addressed" value={r.predicted_risk} colorClass="bg-uncertainty" />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {concepts && concepts.length > 0 && (
        <div className="flex items-center gap-2 mb-4 text-sm">
          <span className="text-muted-foreground">Sort by:</span>
          {([
            ["weakest", "Weakest first"],
            ["uncertain", "Most uncertain"],
            ["name", "Name"],
          ] as [SortMode, string][]).map(([mode, label]) => (
            <button
              key={mode}
              onClick={() => setSortMode(mode)}
              className={`px-2.5 py-1 rounded-md transition-colors ${
                sortMode === mode
                  ? "bg-primary/10 text-primary font-medium"
                  : "text-muted-foreground hover:bg-muted hover:text-foreground"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {sorted?.map((c) => (
          <ConceptCard key={c.id} concept={c} />
        ))}
      </div>
    </div>
  );
}

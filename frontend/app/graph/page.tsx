"use client";
import { memo, useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import ReactFlow, {
  Background,
  BackgroundVariant,
  Controls,
  Edge,
  Handle,
  MarkerType,
  MiniMap,
  Node,
  NodeProps,
  Position,
} from "reactflow";
import "reactflow/dist/style.css";
import { api } from "@/lib/api";
import MetricBar from "@/components/MetricBar";
import type { ConceptState, CourseGraph, CourseGraphNode, GraphNeighbourhood } from "@/types";
import { AlertTriangle, ArrowRight, Network, Search, Target, X } from "lucide-react";

const COURSE_ID = "ml101";
const USER_ID = "demo_user";

const NODE_W = 220;
const NODE_H = 76;

// ---------------------------------------------------------------------------
// Mastery bands -- one colour language shared by nodes, lanes, legend, minimap.
// ---------------------------------------------------------------------------
type Band = "weak" | "developing" | "mastered";

const BANDS: { key: Band; label: string; color: string; hint: string }[] = [
  { key: "weak", label: "Needs work", color: "var(--destructive)", hint: "< 40%" },
  { key: "developing", label: "Developing", color: "var(--warning)", hint: "40–70%" },
  { key: "mastered", label: "Mastered", color: "var(--success)", hint: "≥ 70%" },
];

function bandOf(mastery: number): Band {
  if (mastery >= 0.7) return "mastered";
  if (mastery >= 0.4) return "developing";
  return "weak";
}
const bandColor = (b: Band) => BANDS.find((x) => x.key === b)!.color;

const RELATION_STYLE: Record<string, { color: string; dashed: boolean; label: string }> = {
  PREREQUISITE_OF: { color: "var(--primary)", dashed: false, label: "Prerequisite of" },
  DEPENDS_ON: { color: "var(--warning)", dashed: false, label: "Depends on" },
  RELATED_TO: { color: "var(--muted-foreground)", dashed: true, label: "Related to" },
};
const relStyle = (r: string) => RELATION_STYLE[r] ?? RELATION_STYLE.RELATED_TO;

// ---------------------------------------------------------------------------
// Custom nodes
// ---------------------------------------------------------------------------
type ConceptNodeData = CourseGraphNode & { dimmed: boolean; active: boolean; hub: boolean };

const ConceptNode = memo(function ConceptNode({ data }: NodeProps<ConceptNodeData>) {
  const band = bandOf(data.mastery);
  const color = bandColor(band);
  const lowConfidence = data.confidence < 0.35;
  const pct = Math.round(data.mastery * 100);
  return (
    <div
      className={`group relative rounded-xl bg-card text-card-foreground shadow-sm transition-all duration-200
        ${data.active ? "ring-2 ring-primary shadow-glow scale-[1.03]" : "hover:shadow-md hover:-translate-y-0.5"}
        ${data.dimmed ? "opacity-25" : "opacity-100"}`}
      style={{
        width: NODE_W,
        height: NODE_H,
        border: `1.5px ${lowConfidence ? "dashed" : "solid"} hsl(${color} / ${0.35 + 0.5 * data.confidence})`,
      }}
      title={`${data.name}\nMastery ${pct}% · Confidence ${Math.round(data.confidence * 100)}%`}
    >
      <Handle type="target" position={Position.Left} className="!w-2 !h-2 !border-0 !bg-border" />
      <div className="absolute left-0 top-2 bottom-2 w-1 rounded-full" style={{ background: `hsl(${color})` }} />
      <div className="flex h-full flex-col justify-between py-2.5 pl-4 pr-3">
        <div className="flex items-start justify-between gap-2">
          <span className="text-[13px] font-medium leading-snug line-clamp-2">{data.name}</span>
          {data.hub && (
            <span className="badge badge-primary !px-1.5 !py-0 text-[10px] shrink-0" title="High graph importance">
              hub
            </span>
          )}
        </div>
        <div>
          <div className="flex items-center justify-between text-[11px] text-muted-foreground mb-1">
            <span>
              <span className="font-semibold" style={{ color: `hsl(${color})` }}>
                {pct}%
              </span>{" "}
              mastery
            </span>
            <span>{lowConfidence ? "low confidence" : `${Math.round(data.confidence * 100)}% conf.`}</span>
          </div>
          <div className="h-1.5 w-full rounded-full bg-muted overflow-hidden">
            <div
              className="h-full rounded-full"
              style={{ width: `${pct}%`, background: `hsl(${color})`, opacity: 0.4 + 0.6 * data.confidence }}
            />
          </div>
        </div>
      </div>
      <Handle type="source" position={Position.Right} className="!w-2 !h-2 !border-0 !bg-border" />
    </div>
  );
});

type LaneNodeData = { label: string; color: string; count: number; width: number; height: number };

function LaneNode({ data }: NodeProps<LaneNodeData>) {
  return (
    <div
      className="rounded-2xl border border-dashed"
      style={{
        width: data.width,
        height: data.height,
        background: `hsl(${data.color} / 0.04)`,
        borderColor: `hsl(${data.color} / 0.35)`,
      }}
    >
      <div className="flex items-center gap-2 px-4 pt-3 text-sm font-semibold" style={{ color: `hsl(${data.color})` }}>
        <span className="h-2.5 w-2.5 rounded-full" style={{ background: `hsl(${data.color})` }} />
        {data.label}
        <span className="badge badge-neutral">{data.count}</span>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Layouts
// ---------------------------------------------------------------------------
type Positioned = { id: string; x: number; y: number };

/** Left-to-right layered layout (longest-path layering + barycentre ordering). */
function layeredLayout(nodes: CourseGraphNode[], edges: CourseGraph["edges"]): Positioned[] {
  const ids = new Set(nodes.map((n) => n.id));
  const directed = edges.filter((e) => e.relation !== "RELATED_TO" && ids.has(e.source) && ids.has(e.target));
  const connected = new Set(edges.flatMap((e) => [e.source, e.target]));

  const out = new Map<string, string[]>();
  const indeg = new Map<string, number>();
  nodes.forEach((n) => {
    out.set(n.id, []);
    indeg.set(n.id, 0);
  });
  directed.forEach((e) => {
    out.get(e.source)!.push(e.target);
    indeg.set(e.target, indeg.get(e.target)! + 1);
  });

  // Kahn's algorithm; anything left over (cycles) is appended at layer 0.
  const layer = new Map<string, number>();
  const queue = nodes.filter((n) => indeg.get(n.id) === 0).map((n) => n.id);
  queue.forEach((id) => layer.set(id, 0));
  while (queue.length) {
    const id = queue.shift()!;
    for (const t of out.get(id)!) {
      layer.set(t, Math.max(layer.get(t) ?? 0, layer.get(id)! + 1));
      indeg.set(t, indeg.get(t)! - 1);
      if (indeg.get(t) === 0) queue.push(t);
    }
  }
  nodes.forEach((n) => !layer.has(n.id) && layer.set(n.id, 0));

  const graphNodes = nodes.filter((n) => connected.has(n.id));
  const isolated = nodes.filter((n) => !connected.has(n.id));

  const columns = new Map<number, string[]>();
  graphNodes.forEach((n) => {
    const l = layer.get(n.id)!;
    columns.set(l, [...(columns.get(l) ?? []), n.id]);
  });

  // One barycentre pass so edges cross less.
  const order = new Map<string, number>();
  const parents = new Map<string, string[]>();
  directed.forEach((e) => parents.set(e.target, [...(parents.get(e.target) ?? []), e.source]));
  [...columns.keys()]
    .sort((a, b) => a - b)
    .forEach((l) => {
      const col = columns.get(l)!;
      const score = (id: string) => {
        const ps = (parents.get(id) ?? []).filter((p) => order.has(p));
        return ps.length ? ps.reduce((s, p) => s + order.get(p)!, 0) / ps.length : Infinity;
      };
      col.sort((a, b) => score(a) - score(b));
      col.forEach((id, i) => order.set(id, i));
    });

  const result: Positioned[] = [];
  let maxRows = 0;
  columns.forEach((col, l) => {
    maxRows = Math.max(maxRows, col.length);
    col.forEach((id, i) => result.push({ id, x: l * (NODE_W + 110), y: i * (NODE_H + 28) }));
  });

  // Unconnected concepts go in a tidy grid underneath.
  const top = maxRows * (NODE_H + 28) + 80;
  const perRow = Math.max(4, columns.size);
  isolated.forEach((n, i) =>
    result.push({ id: n.id, x: (i % perRow) * (NODE_W + 24), y: top + Math.floor(i / perRow) * (NODE_H + 20) })
  );
  return result;
}

/** Fallback when no relationships exist: swim-lanes by mastery band. */
function laneLayout(nodes: CourseGraphNode[]): { positions: Positioned[]; lanes: Node<LaneNodeData>[] } {
  const positions: Positioned[] = [];
  const lanes: Node<LaneNodeData>[] = [];
  const PAD = 20;
  const HEADER = 48;
  const GAP = 16;
  let x = 0;
  for (const band of BANDS) {
    const members = nodes
      .filter((n) => bandOf(n.mastery) === band.key)
      .sort((a, b) => b.uncertainty - a.uncertainty || a.name.localeCompare(b.name));
    const cols = Math.min(4, Math.max(1, Math.ceil(members.length / 8)));
    const rows = Math.max(1, Math.ceil(members.length / cols));
    const width = PAD * 2 + cols * NODE_W + (cols - 1) * GAP;
    const height = HEADER + PAD + rows * NODE_H + (rows - 1) * GAP;
    lanes.push({
      id: `lane-${band.key}`,
      type: "lane",
      position: { x, y: 0 },
      data: { label: band.label, color: band.color, count: members.length, width, height },
      draggable: false,
      selectable: false,
      zIndex: -1,
    });
    members.forEach((n, i) =>
      positions.push({
        id: n.id,
        x: x + PAD + (i % cols) * (NODE_W + GAP),
        y: HEADER + Math.floor(i / cols) * (NODE_H + GAP),
      })
    );
    x += width + 40;
  }
  return { positions, lanes };
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------
export default function GraphPage() {
  const [graph, setGraph] = useState<CourseGraph | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [bandFilter, setBandFilter] = useState<Set<Band>>(new Set(BANDS.map((b) => b.key)));
  const [hovered, setHovered] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  // Fetched detail is tagged with the concept it belongs to, so switching
  // selection shows "Loading…" without having to reset state in an effect.
  const [detail, setDetail] = useState<{ id: string; state?: ConceptState; hood?: GraphNeighbourhood }>({ id: "" });
  const state = detail.id === selectedId ? detail.state ?? null : null;
  const neighbourhood = detail.id === selectedId ? detail.hood ?? null : null;

  useEffect(() => {
    api
      .getCourseGraph(COURSE_ID, USER_ID)
      .then(setGraph)
      .catch((e: Error) => setError(e.message));
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    const id = selectedId;
    const merge = (patch: { state?: ConceptState; hood?: GraphNeighbourhood }) =>
      setDetail((d) => (d.id === id ? { ...d, ...patch } : { id, ...patch }));
    api.getConceptState(id, USER_ID).then((s) => merge({ state: s })).catch(() => {});
    api.getConceptGraph(id).then((h) => merge({ hood: h })).catch(() => {});
  }, [selectedId]);

  const nodeTypes = useMemo(() => ({ concept: ConceptNode, lane: LaneNode }), []);

  const byId = useMemo(() => new Map((graph?.nodes ?? []).map((n) => [n.id, n])), [graph]);
  const hasEdges = (graph?.edges.length ?? 0) > 0;

  const visibleNodes = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (graph?.nodes ?? []).filter(
      (n) => bandFilter.has(bandOf(n.mastery)) && (!q || n.name.toLowerCase().includes(q))
    );
  }, [graph, query, bandFilter]);

  const hubThreshold = useMemo(() => {
    const imps = (graph?.nodes ?? []).map((n) => n.importance).filter((v) => v > 0).sort((a, b) => b - a);
    return imps.length ? imps[Math.max(0, Math.floor(imps.length * 0.15) - 1)] : Infinity;
  }, [graph]);

  const focusId = hovered ?? selectedId;
  const neighbours = useMemo(() => {
    if (!focusId || !graph) return null;
    const s = new Set([focusId]);
    graph.edges.forEach((e) => {
      if (e.source === focusId) s.add(e.target);
      if (e.target === focusId) s.add(e.source);
    });
    return s;
  }, [focusId, graph]);

  const { nodes, edges } = useMemo(() => {
    const visibleIds = new Set(visibleNodes.map((n) => n.id));
    const visEdges = (graph?.edges ?? []).filter((e) => visibleIds.has(e.source) && visibleIds.has(e.target));

    let positions: Positioned[];
    let lanes: Node[] = [];
    if (hasEdges) {
      positions = layeredLayout(visibleNodes, visEdges);
    } else {
      const l = laneLayout(visibleNodes);
      positions = l.positions;
      lanes = l.lanes;
    }

    const conceptNodes: Node<ConceptNodeData>[] = positions.map((p) => {
      const n = byId.get(p.id)!;
      return {
        id: n.id,
        type: "concept",
        position: { x: p.x, y: p.y },
        data: {
          ...n,
          hub: n.importance >= hubThreshold,
          active: n.id === selectedId,
          dimmed: neighbours !== null && !neighbours.has(n.id),
        },
      };
    });

    const flowEdges: Edge[] = visEdges.map((e, i) => {
      const st = relStyle(e.relation);
      const touches = focusId !== null && (e.source === focusId || e.target === focusId);
      const faded = focusId !== null && !touches;
      return {
        id: `${e.source}-${e.relation}-${e.target}-${i}`,
        source: e.source,
        target: e.target,
        type: "smoothstep",
        animated: touches && e.relation !== "RELATED_TO",
        style: {
          stroke: `hsl(${st.color})`,
          strokeWidth: touches ? 2.25 : 1.5,
          strokeDasharray: st.dashed ? "5 5" : undefined,
          opacity: faded ? 0.12 : 0.85,
        },
        markerEnd:
          e.relation === "RELATED_TO"
            ? undefined
            : { type: MarkerType.ArrowClosed, width: 16, height: 16, color: `hsl(${st.color})` },
      };
    });

    return { nodes: [...lanes, ...conceptNodes], edges: flowEdges };
  }, [visibleNodes, graph, hasEdges, byId, hubThreshold, selectedId, neighbours, focusId]);

  const counts = useMemo(() => {
    const c: Record<Band, number> = { weak: 0, developing: 0, mastered: 0 };
    (graph?.nodes ?? []).forEach((n) => c[bandOf(n.mastery)]++);
    return c;
  }, [graph]);

  const toggleBand = (b: Band) =>
    setBandFilter((prev) => {
      const next = new Set(prev);
      if (next.has(b)) next.delete(b);
      else next.add(b);
      return next.size ? next : new Set(BANDS.map((x) => x.key));
    });

  const onNodeClick = useCallback((_: unknown, node: Node) => {
    if (node.type !== "concept") return;
    setSelectedId((cur) => (cur === node.id ? null : node.id));
  }, []);

  const selected = selectedId ? byId.get(selectedId) : undefined;
  const nameOf = (id: string) => byId.get(id)?.name ?? id;

  return (
    <div>
      {/* Header */}
      <div className="mb-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="flex items-center justify-center w-11 h-11 rounded-xl bg-primary/10 text-primary shrink-0">
            <Network size={22} />
          </div>
          <div>
            <h1 className="text-2xl font-semibold text-foreground">Knowledge Graph</h1>
            <p className="text-muted-foreground text-sm">
              {graph ? `${graph.nodes.length} concepts · ${graph.edges.length} relationships` : "Loading…"} · click a
              concept to inspect it, hover to trace its links.
            </p>
          </div>
        </div>

        {/* Band filter chips double as the legend */}
        <div className="flex flex-wrap gap-2">
          {BANDS.map((b) => {
            const on = bandFilter.has(b.key);
            return (
              <button
                key={b.key}
                onClick={() => toggleBand(b.key)}
                className={`inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium transition-colors
                  ${on ? "bg-card text-foreground" : "bg-transparent text-muted-foreground opacity-60"}`}
                style={{ borderColor: on ? `hsl(${b.color} / 0.5)` : undefined }}
                title={`${b.hint} mastery — click to toggle`}
              >
                <span className="h-2.5 w-2.5 rounded-full" style={{ background: `hsl(${b.color})` }} />
                {b.label}
                <span className="text-muted-foreground">{counts[b.key]}</span>
              </button>
            );
          })}
        </div>
      </div>

      {error && (
        <div className="alert mb-4">
          <AlertTriangle size={18} className="shrink-0 mt-0.5" />
          <span>Could not load the course graph ({error}). Make sure the FastAPI server is running.</span>
        </div>
      )}

      {graph && !hasEdges && (
        <div className="card mb-4 flex items-start gap-3 !py-3 border-warning/30 bg-warning/5 text-sm">
          <AlertTriangle size={18} className="shrink-0 mt-0.5 text-warning" />
          <span className="text-foreground">
            No prerequisite relationships are loaded, so concepts are grouped by mastery instead. Relationships live
            in Neo4j — start it (<code className="text-xs">bolt://localhost:7687</code>) and restart the backend to see
            the connected graph.
          </span>
        </div>
      )}

      <div className="flex flex-col lg:flex-row gap-4">
        {/* Canvas */}
        <div className="card p-0 overflow-hidden relative flex-1 min-w-0" style={{ height: "calc(100vh - 230px)", minHeight: 520 }}>
          <div className="absolute left-3 top-3 z-10 w-64">
            <div className="relative">
              <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search concepts…"
                className="field !pl-8 !py-1.5 shadow-sm"
              />
            </div>
          </div>

          {graph && graph.nodes.length === 0 ? (
            <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
              No concepts yet — upload course materials to build the graph.
            </div>
          ) : (
            <ReactFlow
              key={`${hasEdges}-${query}-${[...bandFilter].join()}`}
              nodes={nodes}
              edges={edges}
              nodeTypes={nodeTypes}
              onNodeClick={onNodeClick}
              onNodeMouseEnter={(_, n) => n.type === "concept" && setHovered(n.id)}
              onNodeMouseLeave={() => setHovered(null)}
              onPaneClick={() => setSelectedId(null)}
              nodesConnectable={false}
              fitView
              fitViewOptions={{ padding: 0.15 }}
              minZoom={0.15}
              maxZoom={1.75}
              proOptions={{ hideAttribution: true }}
              className="!bg-background"
            >
              <Background variant={BackgroundVariant.Dots} gap={20} size={1.2} color="hsl(var(--border))" />
              <MiniMap
                pannable
                zoomable
                className="!bg-card !border !border-border !rounded-lg overflow-hidden"
                maskColor="hsl(var(--muted) / 0.6)"
                nodeColor={(n) =>
                  n.type === "lane" ? "transparent" : `hsl(${bandColor(bandOf((n.data as ConceptNodeData).mastery))})`
                }
                nodeStrokeWidth={0}
                nodeBorderRadius={6}
              />
              <Controls
                showInteractive={false}
                className="!shadow-sm [&_button]:!bg-card [&_button]:!border-border [&_button]:!fill-foreground"
              />
            </ReactFlow>
          )}

          {hasEdges && (
            <div className="absolute right-3 top-3 z-10 rounded-lg border border-border bg-card/90 backdrop-blur px-3 py-2 text-[11px] text-muted-foreground space-y-1">
              {Object.entries(RELATION_STYLE).map(([k, s]) => (
                <div key={k} className="flex items-center gap-2">
                  <svg width="24" height="6">
                    <line
                      x1="0" y1="3" x2="24" y2="3"
                      stroke={`hsl(${s.color})`}
                      strokeWidth="2"
                      strokeDasharray={s.dashed ? "4 3" : undefined}
                    />
                  </svg>
                  {s.label}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Details panel */}
        <aside className="card lg:w-80 shrink-0 lg:overflow-y-auto" style={{ maxHeight: "calc(100vh - 230px)" }}>
          {!selected ? (
            <div className="flex h-full min-h-40 flex-col items-center justify-center text-center text-sm text-muted-foreground gap-2">
              <Target size={22} className="opacity-60" />
              Select a concept to see its mastery, confidence and relationships.
            </div>
          ) : (
            <div>
              <div className="flex items-start justify-between gap-2 mb-1">
                <h3 className="font-semibold text-foreground leading-snug">{selected.name}</h3>
                <button className="btn-ghost !p-1" onClick={() => setSelectedId(null)} aria-label="Close">
                  <X size={16} />
                </button>
              </div>
              <span
                className="badge mb-4"
                style={{
                  background: `hsl(${bandColor(bandOf(selected.mastery))} / 0.12)`,
                  color: `hsl(${bandColor(bandOf(selected.mastery))})`,
                }}
              >
                {BANDS.find((b) => b.key === bandOf(selected.mastery))!.label}
              </span>

              <MetricBar label="Mastery" value={state?.mastery ?? selected.mastery} colorClass="bg-mastery" />
              <MetricBar label="Confidence" value={state?.confidence ?? selected.confidence} colorClass="bg-confidence" />
              <MetricBar label="Uncertainty" value={state?.uncertainty ?? selected.uncertainty} colorClass="bg-uncertainty" />

              <div className="text-xs text-muted-foreground mt-3">
                {state ? `${state.evidence_count} evidence event${state.evidence_count === 1 ? "" : "s"}` : "Loading…"}
                {state?.last_validated_at && ` · last validated ${new Date(state.last_validated_at).toLocaleDateString()}`}
              </div>

              {state && state.reasons.length > 0 && (
                <div className="mt-4">
                  <div className="text-xs font-medium text-muted-foreground uppercase tracking-wide mb-1.5">Why</div>
                  <ul className="text-sm text-foreground space-y-1 list-disc pl-4">
                    {state.reasons.map((r) => (
                      <li key={r}>{r}</li>
                    ))}
                  </ul>
                </div>
              )}

              {(["prerequisites", "downstream"] as const).map((k) => {
                const list = neighbourhood?.[k] ?? [];
                return (
                  <div key={k} className="mt-4">
                    <div className="text-xs font-medium text-muted-foreground uppercase tracking-wide mb-1.5">
                      {k === "prerequisites" ? "Builds on" : "Unlocks"}
                    </div>
                    {list.length === 0 ? (
                      <div className="text-sm text-muted-foreground">None</div>
                    ) : (
                      <div className="flex flex-wrap gap-1.5">
                        {list.map((id) => (
                          <button key={id} className="badge badge-neutral hover:bg-primary/10 hover:text-primary" onClick={() => setSelectedId(id)}>
                            {nameOf(id)}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}

              <Link href={`/probes?concept=${encodeURIComponent(selected.id)}`} className="btn-primary w-full mt-5">
                <Target size={14} />
                Probe this concept
                <ArrowRight size={14} />
              </Link>
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}

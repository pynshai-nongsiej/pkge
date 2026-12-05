import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Background,
  BackgroundVariant,
  Controls,
  MarkerType,
  MiniMap,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { Link } from "react-router-dom";
import {
  Crosshair,
  Filter,
  GitBranch,
  Maximize2,
  Route,
  Search,
  SlidersHorizontal,
  X,
} from "lucide-react";
import clsx from "clsx";
import { api, ApiError } from "@/services/api";
import { useAsync, useDebounced } from "@/hooks/useAsync";
import { PageHeader } from "@/components/ui/PageHeader";
import { LoadingBlock } from "@/components/ui/Spinner";
import { Modal } from "@/components/ui/Modal";
import { toast } from "@/store/ui";
import { entityMeta } from "@/lib/entityMeta";
import { computeLayout, nodeRadius, type LayoutKind } from "@/graph/layout";
import { EntityNode, type EntityNodeData } from "@/graph/EntityNode";
import type { EdgeDetail, GraphNodeDetail } from "@/types";

const nodeTypes = { entity: EntityNode };

const REL_COLORS = ["#7c5cff", "#2dd4bf", "#f5b34a", "#38bdf8", "#fb7185", "#a78bfa", "#34d399", "#f472b6"];

function relColor(type: string): string {
  let hash = 0;
  for (let index = 0; index < type.length; index += 1) {
    hash = (hash * 31 + type.charCodeAt(index)) % 997;
  }
  return REL_COLORS[hash % REL_COLORS.length];
}

type FlowNode = Node<EntityNodeData>;
type FlowEdge = Edge;

function FitView({ signal }: { signal: string }) {
  const { fitView } = useReactFlow();
  useEffect(() => {
    const timer = window.setTimeout(() => fitView({ padding: 0.2, duration: 400 }), 60);
    return () => window.clearTimeout(timer);
  }, [signal, fitView]);
  return null;
}

function GraphInner() {
  const [search, setSearch] = useState("");
  const debounced = useDebounced(search, 350);
  const [selectedTypes, setSelectedTypes] = useState<string[]>([]);
  const [selectedRelTypes, setSelectedRelTypes] = useState<string[]>([]);
  const [limit, setLimit] = useState(150);
  const [layout, setLayout] = useState<LayoutKind>("force");
  const [center, setCenter] = useState<string | null>(null);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [nodeDetail, setNodeDetail] = useState<GraphNodeDetail | null>(null);
  const [edgeDetail, setEdgeDetail] = useState<EdgeDetail | null>(null);
  const [pathIds, setPathIds] = useState<Set<string> | null>(null);
  const [pathModal, setPathModal] = useState(false);

  const { data, loading, error, reload } = useAsync(
    () =>
      api.getGraph({
        q: debounced || undefined,
        types: selectedTypes.length ? selectedTypes : undefined,
        rel_types: selectedRelTypes.length ? selectedRelTypes : undefined,
        limit,
        center: center || undefined,
        depth: 1,
      }),
    [debounced, selectedTypes.join(","), selectedRelTypes.join(","), limit, center],
  );

  useEffect(() => {
    if (!selectedNodeId) {
      setNodeDetail(null);
      return;
    }
    let cancelled = false;
    api
      .graphNode(selectedNodeId)
      .then((detail) => {
        if (!cancelled) setNodeDetail(detail);
      })
      .catch(() => {
        if (!cancelled) setNodeDetail(null);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedNodeId]);

  const positions = useMemo(() => {
    if (!data) return {};
    return computeLayout(
      data.nodes.map((node) => ({ id: node.id, type: node.type, mention_count: node.mention_count })),
      data.edges,
      layout,
    );
  }, [data, layout]);

  const connectedIds = useMemo(() => {
    if (!data || !selectedNodeId) return null;
    const ids = new Set<string>([selectedNodeId]);
    for (const edge of data.edges) {
      if (edge.source === selectedNodeId) ids.add(edge.target);
      if (edge.target === selectedNodeId) ids.add(edge.source);
    }
    return ids;
  }, [data, selectedNodeId]);

  const flowNodes = useMemo<FlowNode[]>(() => {
    if (!data) return [];
    return data.nodes.map((node) => {
      const meta = entityMeta(node.type);
      return {
        id: node.id,
        type: "entity",
        position: positions[node.id] || { x: 0, y: 0 },
        data: {
          label: node.name,
          type: node.type,
          mentionCount: node.mention_count,
          confidence: node.confidence,
          radius: nodeRadius(node.mention_count),
          dimmed: !!connectedIds && !connectedIds.has(node.id),
          highlighted: !!pathIds?.has(node.id),
          color: meta.color,
        },
        draggable: false,
      };
    });
  }, [data, positions, connectedIds, pathIds]);

  const flowEdges = useMemo<FlowEdge[]>(() => {
    if (!data) return [];
    return data.edges.map((edge) => {
      const color = relColor(edge.type);
      const isPath = !!pathIds && pathIds.has(edge.source) && pathIds.has(edge.target);
      const isConnected = selectedNodeId && (edge.source === selectedNodeId || edge.target === selectedNodeId);
      return {
        id: edge.id,
        source: edge.source,
        target: edge.target,
        type: "default",
        animated: isPath,
        label: isPath || isConnected ? edge.type.replace(/_/g, " ") : undefined,
        labelStyle: { fill: "#c4cbd9", fontSize: 9, fontWeight: 600 },
        labelBgStyle: { fill: "#0b0d13", fillOpacity: 0.85 },
        labelBgPadding: [4, 2] as [number, number],
        labelBgBorderRadius: 4,
        style: {
          stroke: isPath ? "#f5b34a" : color,
          strokeWidth: isPath ? 2.6 : 1 + edge.confidence,
          opacity: isConnected || isPath || !selectedNodeId ? 0.75 : 0.18,
        },
        markerEnd: { type: MarkerType.ArrowClosed, color, width: 14, height: 14 },
      };
    });
  }, [data, pathIds, selectedNodeId]);

  const typeCounts = data?.stats.types || {};
  const relCounts = data?.stats.relationship_types || {};
  const allTypes = Object.keys(typeCounts).filter((type) => type !== "Document" && type !== "Note");
  const allRelTypes = Object.keys(relCounts);

  const toggleType = (type: string) =>
    setSelectedTypes((current) =>
      current.includes(type) ? current.filter((item) => item !== type) : [...current, type],
    );

  const toggleRelType = (type: string) =>
    setSelectedRelTypes((current) =>
      current.includes(type) ? current.filter((item) => item !== type) : [...current, type],
    );

  const onNodeClick = useCallback((_event: React.MouseEvent, node: Node) => {
    setSelectedNodeId(node.id);
    setEdgeDetail(null);
    // On narrow screens the detail column is collapsed; reveal it so the
    // selection is actually visible.
    setFiltersOpen(true);
  }, []);

  const onEdgeClick = useCallback(async (_event: React.MouseEvent, edge: Edge) => {
    setSelectedNodeId(null);
    setFiltersOpen(true);
    try {
      setEdgeDetail(await api.relationshipDetail(edge.id));
    } catch {
      toast.error("Could not load relationship detail.");
    }
  }, []);

  const focusNode = (id: string) => {
    setCenter(id);
    setSelectedNodeId(null);
    setPathIds(null);
  };

  const resetView = () => {
    setCenter(null);
    setSelectedNodeId(null);
    setSelectedRelTypes([]);
    setSelectedTypes([]);
    setSearch("");
    setPathIds(null);
  };

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow="Explorer"
        title="Knowledge graph"
        description="Explore evidence-backed connections. Click a node or edge for details."
        actions={
          <>
            <button className="btn-ghost" onClick={() => setPathModal(true)}>
              <Route size={15} /> Find path
            </button>
            <button className="btn-ghost" onClick={resetView}>
              <Maximize2 size={15} /> Reset view
            </button>
            <button className="btn-ghost lg:hidden" onClick={() => setFiltersOpen((value) => !value)}>
              <SlidersHorizontal size={15} /> Filters
            </button>
          </>
        }
      />

      <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
        <div className="panel relative overflow-hidden">
          <div className="flex flex-wrap items-center gap-2 border-b border-white/[0.06] p-3">
            <div className="relative min-w-[180px] flex-1">
              <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ink-500" />
              <input
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Search nodes…"
                className="input py-2 pl-9 text-xs"
              />
            </div>
            <select
              value={layout}
              onChange={(event) => setLayout(event.target.value as LayoutKind)}
              className="input w-auto py-2 text-xs"
            >
              <option value="force">Force layout</option>
              <option value="radial">Radial layout</option>
              <option value="grid">Grid layout</option>
              <option value="hierarchical">Concentric</option>
            </select>
            {center && (
              <button className="btn-ghost px-2 py-1.5 text-xs" onClick={() => setCenter(null)}>
                <X size={13} /> Exit focus
              </button>
            )}
            {pathIds && (
              <button className="btn-ghost px-2 py-1.5 text-xs text-amber" onClick={() => setPathIds(null)}>
                <X size={13} /> Clear path
              </button>
            )}
          </div>

          <div className="relative h-[calc(100vh-260px)] min-h-[520px]">
            {loading && !data ? (
              <LoadingBlock label="Building graph view…" />
            ) : error && !data ? (
              <div className="flex h-full items-center justify-center text-sm text-rose">{error}</div>
            ) : data && data.nodes.length === 0 ? (
              <div className="flex h-full flex-col items-center justify-center gap-3 text-center">
                <GitBranch size={30} className="text-ink-600" />
                <p className="text-sm font-medium text-white">No nodes match this view</p>
                <p className="max-w-xs text-xs text-ink-500">
                  Ingest content or clear filters to populate the graph.
                </p>
                <button className="btn-ghost text-xs" onClick={resetView}>Clear filters</button>
              </div>
            ) : (
              <ReactFlow
                nodes={flowNodes}
                edges={flowEdges}
                nodeTypes={nodeTypes}
                onNodeClick={onNodeClick}
                onEdgeClick={onEdgeClick}
                onPaneClick={() => {
                  setSelectedNodeId(null);
                  setEdgeDetail(null);
                }}
                nodesDraggable={false}
                nodesConnectable={false}
                elementsSelectable
                proOptions={{ hideAttribution: true }}
                minZoom={0.1}
                maxZoom={2.2}
              >
                <Background variant={BackgroundVariant.Dots} gap={26} size={1} color="rgba(255,255,255,0.09)" />
                <Controls showInteractive={false} />
                <MiniMap
                  pannable
                  zoomable
                  nodeColor={(node) => entityMeta((node.data as EntityNodeData)?.type).color}
                  maskColor="rgba(7,8,12,0.8)"
                />
                <FitView signal={`${data?.stats.total_nodes}-${layout}-${center}-${selectedTypes.join()}-${selectedRelTypes.join()}`} />
              </ReactFlow>
            )}
            {data && (
              <div className="pointer-events-none absolute bottom-3 left-3 flex flex-wrap gap-2 text-[10px] text-ink-400">
                <span className="pointer-events-auto rounded-md border border-white/[0.08] bg-ink-900/80 px-2 py-1">
                  {data.stats.returned_nodes} / {data.stats.total_nodes} nodes
                </span>
                <span className="pointer-events-auto rounded-md border border-white/[0.08] bg-ink-900/80 px-2 py-1">
                  {data.stats.returned_edges} / {data.stats.total_edges} edges
                </span>
                {data.stats.truncated && (
                  <span className="pointer-events-auto rounded-md border border-amber/30 bg-amber/10 px-2 py-1 text-amber">
                    truncated · raise limit
                  </span>
                )}
              </div>
            )}
          </div>
        </div>

        <div className={clsx("space-y-3", filtersOpen ? "block" : "hidden lg:block")}>
          {selectedNodeId && nodeDetail ? (
            <NodePanel
              detail={nodeDetail}
              onFocus={() => focusNode(nodeDetail.node.id)}
              onClose={() => setSelectedNodeId(null)}
            />
          ) : edgeDetail ? (
            <EdgePanel detail={edgeDetail} onClose={() => setEdgeDetail(null)} />
          ) : (
            <div className="panel p-4">
              <div className="mb-3 flex items-center gap-2">
                <Filter size={14} className="text-ink-400" />
                <p className="section-title">Filters</p>
              </div>

              <label className="label">Node limit</label>
              <input
                type="range"
                min={25}
                max={500}
                step={25}
                value={limit}
                onChange={(event) => setLimit(Number(event.target.value))}
                className="w-full accent-accent"
              />
              <p className="mb-3 text-[11px] text-ink-500">{limit} nodes max</p>

              <p className="label">Entity types</p>
              <div className="mb-3 flex flex-wrap gap-1.5">
                {allTypes.length === 0 && <p className="text-xs text-ink-500">No types yet.</p>}
                {allTypes.map((type) => {
                  const meta = entityMeta(type);
                  const active = selectedTypes.includes(type);
                  return (
                    <button
                      key={type}
                      onClick={() => toggleType(type)}
                      className="inline-flex items-center gap-1.5 rounded-full border px-2 py-1 text-[11px] font-medium transition"
                      style={{
                        color: active ? "#fff" : meta.color,
                        borderColor: active ? meta.color : `${meta.color}44`,
                        background: active ? `${meta.color}33` : "transparent",
                      }}
                    >
                      <span className="h-1.5 w-1.5 rounded-full" style={{ background: meta.color }} />
                      {meta.label} <span className="opacity-60">{typeCounts[type]}</span>
                    </button>
                  );
                })}
              </div>

              <p className="label">Relationship types</p>
              <div className="flex max-h-44 flex-wrap gap-1.5 overflow-y-auto">
                {allRelTypes.length === 0 && <p className="text-xs text-ink-500">No relationships yet.</p>}
                {allRelTypes.map((type) => {
                  const active = selectedRelTypes.includes(type);
                  const color = relColor(type);
                  return (
                    <button
                      key={type}
                      onClick={() => toggleRelType(type)}
                      className="inline-flex items-center gap-1.5 rounded-full border px-2 py-1 text-[10px] font-medium uppercase tracking-wide transition"
                      style={{
                        color: active ? "#fff" : color,
                        borderColor: active ? color : `${color}44`,
                        background: active ? `${color}33` : "transparent",
                      }}
                    >
                      {type.replace(/_/g, " ")} <span className="opacity-60">{relCounts[type]}</span>
                    </button>
                  );
                })}
              </div>

              {(selectedTypes.length > 0 || selectedRelTypes.length > 0) && (
                <button className="btn-ghost mt-3 w-full text-xs" onClick={() => { setSelectedTypes([]); setSelectedRelTypes([]); }}>
                  Clear filters
                </button>
              )}
            </div>
          )}

          <div className="panel p-4 text-[11px] text-ink-500">
            <p className="mb-1.5 font-semibold text-ink-300">Legend</p>
            <div className="space-y-1">
              <p>· Node size reflects mention count</p>
              <p>· Edge colour encodes relationship type</p>
              <p>· Click a node, then <span className="text-ink-300">Focus</span> to lazy-load its neighbourhood</p>
            </div>
          </div>
        </div>
      </div>

      <PathModal
        open={pathModal}
        onClose={() => setPathModal(false)}
        nodes={(data?.nodes || []).map((node) => ({ id: node.id, name: node.name, type: node.type }))}
        onFound={(ids) => {
          setPathIds(ids);
          setPathModal(false);
          toast.success(`Shortest path highlighted (${ids.size - 1} hop${ids.size - 1 === 1 ? "" : "s"}).`);
        }}
      />
    </div>
  );
}

function NodePanel({
  detail,
  onFocus,
  onClose,
}: {
  detail: GraphNodeDetail;
  onFocus: () => void;
  onClose: () => void;
}) {
  const meta = entityMeta(detail.node.type);
  return (
    <div className="panel p-4">
      <div className="mb-3 flex items-start justify-between">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-wide" style={{ color: meta.color }}>{meta.label}</p>
          <h3 className="text-base font-bold text-white">{detail.node.name}</h3>
        </div>
        <button onClick={onClose} className="text-ink-500 hover:text-white" aria-label="Close"><X size={15} /></button>
      </div>
      {detail.node.description && <p className="mb-3 text-xs leading-relaxed text-ink-300">{detail.node.description}</p>}
      <div className="mb-3 grid grid-cols-3 gap-2 text-center">
        <Metric label="Mentions" value={detail.node.mention_count} />
        <Metric label="Degree" value={detail.degree} />
        <Metric label="Confidence" value={`${Math.round(detail.node.confidence * 100)}%`} />
      </div>
      <div className="flex gap-2">
        <button className="btn-ghost flex-1 px-2 py-1.5 text-xs" onClick={onFocus}>
          <Crosshair size={13} /> Focus
        </button>
        <Link to={`/entities/${detail.node.id}`} className="btn-primary flex-1 px-2 py-1.5 text-xs">
          Details
        </Link>
      </div>
      {detail.outgoing.length > 0 && (
        <div className="mt-3">
          <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-wide text-ink-500">Outgoing</p>
          <div className="space-y-1">
            {detail.outgoing.slice(0, 6).map((edge) => (
              <div key={edge.id} className="flex items-center gap-1.5 text-[11px]">
                <span className="rounded bg-white/[0.05] px-1.5 py-0.5 text-[9px] uppercase text-ink-400">{edge.type.replace(/_/g, " ")}</span>
                <span className="truncate text-ink-300">{edge.target}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function EdgePanel({ detail, onClose }: { detail: EdgeDetail; onClose: () => void }) {
  return (
    <div className="panel p-4">
      <div className="mb-3 flex items-start justify-between">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-wide text-accent-soft">Relationship</p>
          <h3 className="text-sm font-bold text-white">{detail.edge.type.replace(/_/g, " ")}</h3>
        </div>
        <button onClick={onClose} className="text-ink-500 hover:text-white" aria-label="Close"><X size={15} /></button>
      </div>
      <div className="mb-3 space-y-1 rounded-lg border border-white/[0.06] bg-white/[0.02] p-2.5 text-xs">
        <Link to={`/entities/${detail.source.id}`} className="block font-semibold text-white hover:text-accent-soft">{detail.source.name}</Link>
        <p className="text-[10px] uppercase tracking-wide text-ink-500">→ {detail.edge.type.replace(/_/g, " ")} →</p>
        <Link to={`/entities/${detail.target.id}`} className="block font-semibold text-white hover:text-accent-soft">{detail.target.name}</Link>
      </div>
      <div className="mb-2 flex items-center justify-between text-[11px] text-ink-500">
        <span>Confidence {Math.round(detail.edge.confidence * 100)}%</span>
        <span className="chip">{detail.edge.origin}</span>
      </div>
      {detail.edge.evidence && (
        <blockquote className="rounded-lg border-l-2 border-accent/50 bg-white/[0.02] px-3 py-2 text-xs italic text-ink-300">
          “{detail.edge.evidence}”
        </blockquote>
      )}
      {(detail.document_title || detail.note_title) && (
        <p className="mt-2 text-[11px] text-ink-500">
          Source: {detail.document_title || detail.note_title}
        </p>
      )}
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-lg border border-white/[0.06] bg-white/[0.02] py-1.5">
      <p className="text-sm font-bold text-white">{value}</p>
      <p className="text-[9px] uppercase tracking-wide text-ink-500">{label}</p>
    </div>
  );
}

function PathModal({
  open,
  onClose,
  nodes,
  onFound,
}: {
  open: boolean;
  onClose: () => void;
  nodes: Array<{ id: string; name: string; type: string }>;
  onFound: (ids: Set<string>) => void;
}) {
  const [source, setSource] = useState("");
  const [target, setTarget] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setResult(null);
      setBusy(false);
    }
  }, [open]);

  const find = async () => {
    if (!source || !target) {
      setResult("Choose a start and end node.");
      return;
    }
    if (source === target) {
      setResult("Choose two different nodes.");
      return;
    }
    setBusy(true);
    setResult(null);
    try {
      const path = await api.graphPath(source, target, 6);
      const ids = new Set(path.nodes.map((node) => node.id));
      onFound(ids);
    } catch (err) {
      setResult(err instanceof ApiError ? err.message : "No path found.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Find shortest path"
      description="Discover how two entities connect through your graph (up to 6 hops)."
      footer={
        <>
          <button className="btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn-primary" onClick={find} disabled={busy}>
            <Route size={15} /> {busy ? "Searching…" : "Find path"}
          </button>
        </>
      }
    >
      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <label className="label">From</label>
          <select className="input" value={source} onChange={(event) => setSource(event.target.value)}>
            <option value="">Select node…</option>
            {nodes.map((node) => <option key={node.id} value={node.id}>{node.name}</option>)}
          </select>
        </div>
        <div>
          <label className="label">To</label>
          <select className="input" value={target} onChange={(event) => setTarget(event.target.value)}>
            <option value="">Select node…</option>
            {nodes.map((node) => <option key={node.id} value={node.id}>{node.name}</option>)}
          </select>
        </div>
      </div>
      {result && <p className="mt-3 text-xs text-rose">{result}</p>}
      <p className="mt-3 text-[11px] text-ink-500">
        Path search uses the active graph store. Only visible nodes can be selected.
      </p>
    </Modal>
  );
}

export function GraphPage() {
  return (
    <ReactFlowProvider>
      <GraphInner />
    </ReactFlowProvider>
  );
}

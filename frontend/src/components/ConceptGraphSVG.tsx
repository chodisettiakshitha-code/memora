import React, { useMemo } from "react";
import { Trash2 } from "lucide-react";

export interface GraphNode {
  id: number;
  name: string;
  subject_name: string;
  subject_color: string;
  current_retention?: number | null;
  latest_score?: number | null;
  data_status: string;
  is_weak_foundation: boolean;
}

export interface GraphEdge {
  id: number;
  prerequisite_topic_id: number;
  dependent_topic_id: number;
  strength: number;
  rationale: string;
  is_auto_inferred: boolean;
}

export const ConceptGraphSVG: React.FC<{
  nodes: GraphNode[];
  edges: GraphEdge[];
  selectedNodeId: number | null;
  onSelectNode: (id: number) => void;
  onDeleteEdge?: (edgeId: number) => void;
}> = ({ nodes, edges, selectedNodeId, onSelectNode, onDeleteEdge }) => {
  const layout = useMemo(() => {
    if (nodes.length === 0) return { positions: {}, width: 700, height: 260 };

    // Compute topological depth (longest path from root prerequisites)
    const inDeg: Record<number, number> = {};
    const children: Record<number, number[]> = {};
    nodes.forEach((n) => {
      inDeg[n.id] = 0;
      children[n.id] = [];
    });
    edges.forEach((e) => {
      if (children[e.prerequisite_topic_id] && inDeg[e.dependent_topic_id] !== undefined) {
        children[e.prerequisite_topic_id].push(e.dependent_topic_id);
        inDeg[e.dependent_topic_id] += 1;
      }
    });

    const depth: Record<number, number> = {};
    nodes.forEach((n) => (depth[n.id] = 0));

    // Relax edges up to |V| times to assign clean horizontal layers
    for (let step = 0; step < nodes.length; step++) {
      edges.forEach((e) => {
        if (depth[e.prerequisite_topic_id] !== undefined && depth[e.dependent_topic_id] !== undefined) {
          if (depth[e.dependent_topic_id] < depth[e.prerequisite_topic_id] + 1) {
            depth[e.dependent_topic_id] = Math.min(nodes.length - 1, depth[e.prerequisite_topic_id] + 1);
          }
        }
      });
    }

    const byLayer: Record<number, GraphNode[]> = {};
    nodes.forEach((n) => {
      const l = depth[n.id] || 0;
      byLayer[l] = byLayer[l] || [];
      byLayer[l].push(n);
    });

    const maxLayer = Math.max(...Object.keys(byLayer).map(Number), 0);
    const maxPerLayer = Math.max(...Object.values(byLayer).map((arr) => arr.length), 1);

    const colWidth = 220;
    const rowHeight = 96;
    const width = Math.max(680, (maxLayer + 1) * colWidth + 60);
    const height = Math.max(260, maxPerLayer * rowHeight + 60);

    const positions: Record<number, { x: number; y: number }> = {};
    Object.entries(byLayer).forEach(([layerStr, layerNodes]) => {
      const l = Number(layerStr);
      const x = 110 + l * colWidth;
      const totalH = (layerNodes.length - 1) * rowHeight;
      const startY = height / 2 - totalH / 2;
      layerNodes.forEach((n, idx) => {
        positions[n.id] = { x, y: startY + idx * rowHeight };
      });
    });

    return { positions, width, height };
  }, [nodes, edges]);

  const nodeStroke = (n: GraphNode) => {
    if (n.current_retention === null || n.current_retention === undefined) return "#94A3B8";
    if (n.current_retention < 55) return "#E35D6A";
    if (n.current_retention < 75) return "#E8A23A";
    return "#16A37A";
  };

  if (nodes.length === 0) {
    return (
      <div className="flex h-52 items-center justify-center rounded-xl bg-slate-50/70 text-xs text-slate-500 dark:bg-slate-800/40">
        No confirmed topics in this view yet. Add or confirm topics to build your concept dependency graph.
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="overflow-x-auto rounded-xl border border-slate-100 bg-slate-50/60 p-3 dark:border-slate-800 dark:bg-slate-900/50">
        <svg
          viewBox={`0 0 ${layout.width} ${layout.height}`}
          className="h-auto min-w-[640px] w-full"
        >
          <defs>
            <marker
              id="dep-arrow"
              viewBox="0 0 10 10"
              refX="9"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#6558E8" />
            </marker>
            <marker
              id="dep-arrow-warn"
              viewBox="0 0 10 10"
              refX="9"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#E35D6A" />
            </marker>
          </defs>

          {/* Edges */}
          {edges.map((e) => {
            const from = layout.positions[e.prerequisite_topic_id];
            const to = layout.positions[e.dependent_topic_id];
            if (!from || !to) return null;
            const prereqNode = nodes.find((n) => n.id === e.prerequisite_topic_id);
            const isRiskEdge = !!prereqNode?.is_weak_foundation;

            const x1 = from.x + 84;
            const y1 = from.y;
            const x2 = to.x - 86;
            const y2 = to.y;
            const midX = (x1 + x2) / 2;

            return (
              <g key={e.id}>
                <path
                  d={`M ${x1} ${y1} C ${midX} ${y1}, ${midX} ${y2}, ${x2} ${y2}`}
                  fill="none"
                  stroke={isRiskEdge ? "#E35D6A" : "#6558E8"}
                  strokeOpacity={isRiskEdge ? 0.85 : 0.45}
                  strokeWidth={isRiskEdge ? 2.4 : 1.8}
                  strokeDasharray={e.is_auto_inferred ? "5 3" : undefined}
                  markerEnd={isRiskEdge ? "url(#dep-arrow-warn)" : "url(#dep-arrow)"}
                />
              </g>
            );
          })}

          {/* Nodes */}
          {nodes.map((n) => {
            const pos = layout.positions[n.id];
            if (!pos) return null;
            const isSelected = selectedNodeId === n.id;
            const stroke = nodeStroke(n);

            return (
              <g
                key={n.id}
                transform={`translate(${pos.x - 84}, ${pos.y - 28})`}
                onClick={() => onSelectNode(n.id)}
                className="cursor-pointer"
              >
                <rect
                  width="168"
                  height="56"
                  rx="12"
                  fill="currentColor"
                  className="text-white dark:text-slate-800"
                  stroke={isSelected ? "#6558E8" : stroke}
                  strokeWidth={isSelected ? 2.6 : 1.8}
                />
                <circle cx="14" cy="18" r="4.5" fill={stroke} />
                <text
                  x="25"
                  y="22"
                  className="fill-slate-900 text-[11px] font-semibold dark:fill-slate-100"
                >
                  {n.name.length > 20 ? `${n.name.slice(0, 19)}…` : n.name}
                </text>
                <text x="14" y="42" className="fill-slate-500 text-[10px] dark:fill-slate-400">
                  {n.current_retention !== null && n.current_retention !== undefined
                    ? `Est. ${Math.round(n.current_retention)}%`
                    : "Collecting data"}
                  {n.is_weak_foundation ? " · Weak link" : ""}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      {/* Edge Legend & Removal */}
      {edges.length > 0 && onDeleteEdge ? (
        <div className="flex flex-wrap gap-2">
          {edges.map((e) => {
            const p = nodes.find((n) => n.id === e.prerequisite_topic_id);
            const d = nodes.find((n) => n.id === e.dependent_topic_id);
            if (!p || !d) return null;
            return (
              <span
                key={e.id}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
                title={e.rationale}
              >
                <span>{p.name} → {d.name}</span>
                {e.is_auto_inferred ? <span className="text-[10px] text-slate-400">(auto)</span> : null}
                <button
                  type="button"
                  onClick={() => onDeleteEdge(e.id)}
                  className="text-slate-400 hover:text-[#E35D6A]"
                  title="Remove dependency"
                >
                  <Trash2 className="h-3 w-3" />
                </button>
              </span>
            );
          })}
        </div>
      ) : null}
    </div>
  );
};

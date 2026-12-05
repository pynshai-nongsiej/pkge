import {
  forceCenter,
  forceCollide,
  forceLink,
  forceManyBody,
  forceSimulation,
  forceX,
  forceY,
} from "d3-force";

export type LayoutKind = "force" | "radial" | "grid" | "hierarchical";

export interface LayoutNode {
  id: string;
  type?: string;
  mention_count?: number;
}

export interface LayoutEdge {
  source: string;
  target: string;
}

export interface Position {
  x: number;
  y: number;
}

interface SimNode extends LayoutNode {
  x: number;
  y: number;
  vx?: number;
  vy?: number;
  index?: number;
}

export function computeLayout(
  nodes: LayoutNode[],
  edges: LayoutEdge[],
  kind: LayoutKind,
): Record<string, Position> {
  const positions: Record<string, Position> = {};
  if (nodes.length === 0) return positions;
  if (nodes.length === 1) {
    positions[nodes[0].id] = { x: 0, y: 0 };
    return positions;
  }

  if (kind === "grid") {
    const cols = Math.ceil(Math.sqrt(nodes.length));
    const spacing = 150;
    nodes.forEach((node, index) => {
      positions[node.id] = {
        x: (index % cols) * spacing - ((cols - 1) * spacing) / 2,
        y: Math.floor(index / cols) * spacing - ((Math.ceil(nodes.length / cols) - 1) * spacing) / 2,
      };
    });
    return positions;
  }

  if (kind === "radial" || kind === "hierarchical") {
    const radius = Math.max(260, nodes.length * 15);
    const sorted = [...nodes].sort((a, b) => (a.type || "").localeCompare(b.type || ""));
    sorted.forEach((node, index) => {
      const angle = (index / sorted.length) * Math.PI * 2 - Math.PI / 2;
      const ring = kind === "hierarchical" && index % 3 === 0 ? 0.62 : 1;
      positions[node.id] = {
        x: Math.cos(angle) * radius * ring,
        y: Math.sin(angle) * radius * ring,
      };
    });
    return positions;
  }

  // Force-directed layout, run synchronously for deterministic rendering.
  const simNodes: SimNode[] = nodes.map((node, index) => {
    const angle = (index / nodes.length) * Math.PI * 2;
    const radius = 80 + (index % 7) * 34;
    return {
      ...node,
      x: Math.cos(angle) * radius,
      y: Math.sin(angle) * radius,
    };
  });
  const byId = new Map(simNodes.map((node) => [node.id, node]));
  const links = edges
    .filter((edge) => byId.has(edge.source) && byId.has(edge.target))
    .map((edge) => ({ source: edge.source, target: edge.target }));

  const simulation = forceSimulation(simNodes as never[])
    .force("charge", forceManyBody().strength(-260))
    .force(
      "link",
      forceLink(links as never[])
        .id((node) => (node as unknown as SimNode).id)
        .distance(110)
        .strength(0.5),
    )
    .force("center", forceCenter(0, 0))
    .force("x", forceX(0).strength(0.04))
    .force("y", forceY(0).strength(0.04))
    .force(
      "collide",
      forceCollide().radius((node) => nodeRadius((node as unknown as SimNode).mention_count) + 14),
    )
    .stop();

  const iterations = nodes.length > 260 ? 160 : 300;
  simulation.tick(iterations);

  for (const node of simNodes) {
    positions[node.id] = { x: node.x, y: node.y };
  }
  return positions;
}

export function nodeRadius(mentionCount = 0): number {
  return 20 + Math.min(26, Math.sqrt(Math.max(0, mentionCount)) * 6);
}

import { describe, expect, it } from "vitest";
import { computeLayout, nodeRadius } from "@/graph/layout";

const NODES = [
  { id: "a", type: "Person", mention_count: 10 },
  { id: "b", type: "Technology", mention_count: 4 },
  { id: "c", type: "Concept", mention_count: 1 },
  { id: "d", type: "Organization", mention_count: 7 },
];
const EDGES = [
  { source: "a", target: "b" },
  { source: "b", target: "c" },
  { source: "a", target: "d" },
];

describe("graph layout", () => {
  it("positions every node for each layout", () => {
    for (const kind of ["force", "radial", "grid", "hierarchical"] as const) {
      const positions = computeLayout(NODES, EDGES, kind);
      expect(Object.keys(positions)).toHaveLength(NODES.length);
      for (const node of NODES) {
        expect(Number.isFinite(positions[node.id].x)).toBe(true);
        expect(Number.isFinite(positions[node.id].y)).toBe(true);
      }
    }
  });

  it("handles empty and single-node graphs", () => {
    expect(computeLayout([], [], "force")).toEqual({});
    expect(computeLayout([{ id: "solo" }], [], "force")).toEqual({ solo: { x: 0, y: 0 } });
  });

  it("produces distinct grid positions", () => {
    const positions = computeLayout(NODES, EDGES, "grid");
    const keys = new Set(Object.values(positions).map((p) => `${p.x}:${p.y}`));
    expect(keys.size).toBe(NODES.length);
  });

  it("scales node radius with mention count and clamps", () => {
    expect(nodeRadius(0)).toBe(20);
    expect(nodeRadius(4)).toBeGreaterThan(nodeRadius(0));
    expect(nodeRadius(10_000)).toBeLessThanOrEqual(46);
  });
});

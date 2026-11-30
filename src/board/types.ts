/** A baked neighbourhood board, as written by tools/bake-map.mjs. Coordinates are local metres: +x east, +y north. */
export type RoadClass = 'A' | 'B' | 'C' | 'S' | 'F'; // arterial, collector, residential, service, footpath

export interface BoardData {
  slug: string;
  label: string;
  /** [lat, lon] of the home address. */
  center: [number, number];
  /** Board radius in metres. */
  R: number;
  attribution: string;
  tiles: string;
  /** Drawable road polylines, flat [x0, y0, x1, y1, ...]; b = 1 on bridges. */
  roads: { c: RoadClass; b: 0 | 1; p: number[] }[];
  /** Street-name label lines. */
  names: { n: string; p: number[] }[];
  /** Building footprints; h is height in metres, 0 when unknown. */
  bld: { h: number; p: number[] }[];
  green: { k: string; p: number[] }[];
  water: { k: string; p: number[] }[];
  pois: { t: string; n: string; x: number; y: number }[];
  /** Road graph nodes, flat [x, y, isRim, ...]. Rim nodes are where a road leaves the board (spawn points). */
  nodes: number[];
  /** Road graph edges: [nodeA, nodeB, class, isBridge]. Ground units move only along these. */
  edges: [number, number, RoadClass, 0 | 1][];
  /** Waterway graph nodes (canals, rivers), flat [x, y, isRim, ...]. Boats move only along these. */
  wnodes: number[];
  /** Waterway graph edges: [nodeA, nodeB]. */
  wedges: [number, number][];
}

/** Even-odd point-in-polygon test on a flat [x0, y0, x1, y1, ...] ring. */
export function pointInRing(x: number, y: number, p: number[]): boolean {
  let inside = false;
  for (let i = 0, j = p.length - 2; i < p.length; j = i, i += 2) {
    if ((p[i + 1] > y) !== (p[j + 1] > y) && x < ((p[j] - p[i]) * (y - p[i + 1])) / (p[j + 1] - p[i + 1]) + p[i]) inside = !inside;
  }
  return inside;
}

export function inWater(board: BoardData, x: number, y: number): boolean {
  return board.water.some((w) => pointInRing(x, y, w.p));
}

/**
 * Street edges that are over water without being a bridge. Must be empty: nothing on foot or wheels
 * may cross water except on a bridge.
 */
export function wetStreetEdges(board: BoardData, samples = 5): number[] {
  const bad: number[] = [];
  board.edges.forEach(([a, b, , bridge], i) => {
    if (bridge) return;
    const ax = board.nodes[a * 3], ay = board.nodes[a * 3 + 1], bx = board.nodes[b * 3], by = board.nodes[b * 3 + 1];
    for (let s = 0; s < samples; s++) {
      const t = (s + 0.5) / samples;
      if (inWater(board, ax + (bx - ax) * t, ay + (by - ay) * t)) { bad.push(i); return; }
    }
  });
  return bad;
}

/** Number of rim nodes reachable from the node nearest the home, travelling only on the given classes. */
export function reachableRimNodes(board: BoardData, allowed: ReadonlySet<RoadClass>): number {
  const n = board.nodes.length / 3;
  const adj: number[][] = Array.from({ length: n }, () => []);
  for (const [a, b, c] of board.edges) {
    if (!allowed.has(c)) continue;
    adj[a].push(b);
    adj[b].push(a);
  }
  let home = -1, best = Infinity;
  for (let i = 0; i < n; i++) {
    if (!adj[i].length) continue;
    const d = Math.hypot(board.nodes[i * 3], board.nodes[i * 3 + 1]);
    if (d < best) { best = d; home = i; }
  }
  if (home < 0) return 0;
  const seen = new Uint8Array(n);
  const stack = [home];
  seen[home] = 1;
  let rim = 0;
  while (stack.length) {
    const u = stack.pop()!;
    if (board.nodes[u * 3 + 2]) rim++;
    for (const v of adj[u]) if (!seen[v]) { seen[v] = 1; stack.push(v); }
  }
  return rim;
}

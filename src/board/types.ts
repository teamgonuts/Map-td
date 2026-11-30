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
  /** Drawable road polylines, flat [x0, y0, x1, y1, ...]. */
  roads: { c: RoadClass; p: number[] }[];
  /** Street-name label lines. */
  names: { n: string; p: number[] }[];
  /** Building footprints; h is height in metres, 0 when unknown. */
  bld: { h: number; p: number[] }[];
  green: { k: string; p: number[] }[];
  water: { k: string; p: number[] }[];
  pois: { t: string; n: string; x: number; y: number }[];
  /** Road graph nodes, flat [x, y, isRim, ...]. Rim nodes are where a road leaves the board (spawn points). */
  nodes: number[];
  /** Road graph edges: [nodeA, nodeB, class]. */
  edges: [number, number, RoadClass][];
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

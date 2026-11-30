import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { inWater, reachableRimNodes, wetStreetEdges, type BoardData, type RoadClass } from '../src/board/types';

const STREETS: ReadonlySet<RoadClass> = new Set(['A', 'B', 'C', 'S']);
const load = (slug: string): BoardData => JSON.parse(readFileSync(`poc/maps/${slug}.json`, 'utf8'));

// Regression: vector tiles drop the shared vertex where straight streets cross, and long straight
// streets can cross the board with both endpoints outside it. Either bug leaves the home cut off.
describe.each(['amsterdam', 'amstelveld', 'baker-street', 'painted-ladies'])('baked board %s', (slug) => {
  const board = load(slug);
  it('has buildings, streets and a road graph', () => {
    expect(board.bld.length).toBeGreaterThan(50);
    expect(board.roads.length).toBeGreaterThan(20);
    expect(board.nodes.length % 3).toBe(0);
  });
  it('lets street traffic reach the home from several directions', () => {
    expect(reachableRimNodes(board, STREETS)).toBeGreaterThanOrEqual(4);
  });
  it('never routes street traffic across water except on a bridge', () => {
    expect(wetStreetEdges(board)).toEqual([]);
  });
  it('puts the home on dry land', () => {
    expect(inWater(board, 0, 0)).toBe(false);
  });
  it('keeps every node inside the board circle', () => {
    for (let i = 0; i < board.nodes.length; i += 3) {
      expect(Math.hypot(board.nodes[i], board.nodes[i + 1])).toBeLessThanOrEqual(board.R + 0.2);
    }
  });
});

describe('amsterdam canals', () => {
  const board = load('amsterdam');
  it('has water, bridges and a navigable waterway network', () => {
    expect(board.water.length).toBeGreaterThan(0);
    expect(board.edges.filter((e) => e[3] === 1).length).toBeGreaterThan(0);
    expect(board.wedges.length).toBeGreaterThan(3);
  });
  it('keeps waterway nodes in the water', () => {
    let wet = 0;
    for (let i = 0; i < board.wnodes.length; i += 3) if (inWater(board, board.wnodes[i], board.wnodes[i + 1])) wet++;
    expect(wet / (board.wnodes.length / 3)).toBeGreaterThan(0.8);
  });
});

// Owner requirement (round 6): units march from one house to the other along the real route.
describe('march routes between the two Amsterdam houses', () => {
  type Link = { a: string; b: string; routes: { name: string; kind: string; len: number; pts: [number, number][] }[]; water: { len: number; pts: [number, number][] } | null };
  const link: Link = JSON.parse(readFileSync('poc/maps/link-amsterdam-amstelveld.json', 'utf8'));
  const ends = [load(link.a), load(link.b)];
  const metres = (board: BoardData, [lon, lat]: [number, number]): [number, number] => [
    (lon - board.center[1]) * 111320 * Math.cos((board.center[0] * Math.PI) / 180),
    (lat - board.center[0]) * 111320,
  ];
  const crow = Math.hypot(...metres(ends[0], [ends[1].center[1], ends[1].center[0]]));

  it('offers several street routes and one by water', () => {
    expect(link.routes.filter((r) => r.kind === 'road').length).toBeGreaterThanOrEqual(2);
    expect(link.routes.some((r) => r.kind === 'path')).toBe(true);
    expect(link.water).not.toBeNull();
  });
  it('starts each route at one house and ends it at the other', () => {
    for (const r of link.routes) {
      expect(Math.hypot(...metres(ends[0], r.pts[0]))).toBeLessThan(40);
      expect(Math.hypot(...metres(ends[1], r.pts[r.pts.length - 1]))).toBeLessThan(40);
      expect(r.len).toBeGreaterThanOrEqual(crow); // a real route is never shorter than the straight line
      expect(r.len).toBeLessThan(crow * 2.2);
    }
  });
  it('crosses water inside each zone only where the board has a bridge', () => {
    for (const board of ends) {
      const bridges = board.edges.filter((e) => e[3] === 1).map((e) => [board.nodes[e[0] * 3], board.nodes[e[0] * 3 + 1], board.nodes[e[1] * 3], board.nodes[e[1] * 3 + 1]]);
      const nearBridge = (x: number, y: number) => bridges.some(([ax, ay, bx, by]) => {
        const dx = bx - ax, dy = by - ay, t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)));
        return Math.hypot(x - ax - t * dx, y - ay - t * dy) < 12;
      });
      for (const r of link.routes) {
        const pts = r.pts.map((p) => metres(board, p));
        for (let i = 0; i + 1 < pts.length; i++) {
          const [ax, ay] = pts[i], [bx, by] = pts[i + 1], n = Math.ceil(Math.hypot(bx - ax, by - ay) / 4);
          for (let k = 0; k <= n; k++) {
            const x = ax + ((bx - ax) * k) / n, y = ay + ((by - ay) * k) / n;
            if (Math.hypot(x, y) > board.R - 5 || !inWater(board, x, y)) continue;
            expect(nearBridge(x, y), `${r.name} is in the water at ${x.toFixed(0)},${y.toFixed(0)} on ${board.slug}`).toBe(true);
          }
        }
      }
    }
  });
});

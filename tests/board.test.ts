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

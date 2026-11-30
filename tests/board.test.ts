import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { reachableRimNodes, type BoardData, type RoadClass } from '../src/board/types';

const STREETS: ReadonlySet<RoadClass> = new Set(['A', 'B', 'C', 'S']);
const load = (slug: string): BoardData => JSON.parse(readFileSync(`poc/maps/${slug}.json`, 'utf8'));

// Regression: vector tiles drop the shared vertex where straight streets cross, and long straight
// streets can cross the board with both endpoints outside it. Either bug leaves the home cut off.
describe.each(['baker-street', 'painted-ladies'])('baked board %s', (slug) => {
  const board = load(slug);
  it('has buildings, streets and a road graph', () => {
    expect(board.bld.length).toBeGreaterThan(50);
    expect(board.roads.length).toBeGreaterThan(20);
    expect(board.nodes.length % 3).toBe(0);
  });
  it('lets street traffic reach the home from several directions', () => {
    expect(reachableRimNodes(board, STREETS)).toBeGreaterThanOrEqual(4);
  });
  it('keeps every node inside the board circle', () => {
    for (let i = 0; i < board.nodes.length; i += 3) {
      expect(Math.hypot(board.nodes[i], board.nodes[i + 1])).toBeLessThanOrEqual(board.R + 0.2);
    }
  });
});

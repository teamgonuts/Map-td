import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

// Campaign levels are baked by tools/bake-level.mjs from the real street and waterway graph around Centraal Station:
// Level 1 is the short intro on the station square, the Singel level is the larger one kept for later in the campaign.
type LL = [number, number];
interface Level {
  center: [number, number];
  start: { name: string; ll: LL };
  landmark: { front: LL; width: number; depth: number; faces: number; hide: number[]; keep: { h: number; rings: LL[][] }[]; cover: LL[][] } | null;
  lanes: { id: string; goal: string; len: number; pts: LL[] }[];
  boat: { len: number; pts: LL[] } | null;
  pads: [number, number, number, number, number][];
}
const load = (slug: string): Level => JSON.parse(readFileSync(`poc/maps/level-${slug}.json`, 'utf8'));
const level = load('centraal'), singel = load('singel');
const metres = (a: LL, b: LL) => Math.hypot((a[0] - b[0]) * 111320 * Math.cos((level.center[0] * Math.PI) / 180), (a[1] - b[1]) * 111320);
const toSegment = (p: LL, a: LL, b: LL) => {
  const k = 111320 * Math.cos((level.center[0] * Math.PI) / 180), ax = (a[0] - p[0]) * k, ay = (a[1] - p[1]) * 111320, bx = (b[0] - p[0]) * k, by = (b[1] - p[1]) * 111320;
  const dx = bx - ax, dy = by - ay, t = Math.max(0, Math.min(1, -(ax * dx + ay * dy) / (dx * dx + dy * dy || 1)));
  return Math.hypot(ax + t * dx, ay + t * dy);
};
const toLine = (p: LL, pts: LL[]) => { let d = Infinity; for (let i = 0; i + 1 < pts.length; i++) d = Math.min(d, toSegment(p, pts[i], pts[i + 1])); return d; };
const padsBesideRoutes = (lv: Level) => {
  const lines = [...lv.lanes.map((l) => l.pts), ...(lv.boat ? [lv.boat.pts] : [])];
  for (const [lon, lat] of lv.pads) {
    const d = Math.min(...lines.map((pts) => toLine([lon, lat], pts)));
    expect(d).toBeGreaterThan(5);
    expect(d).toBeLessThan(60);
  }
};

describe('level 1, the station square', () => {
  it('is a short intro: two streets off the square and a handful of build spots', () => {
    expect(level.lanes.map((l) => l.goal)).toEqual(['Damrak', 'Zeedijk']);
    for (const lane of level.lanes) {
      expect(metres(lane.pts[0], level.start.ll)).toBeLessThan(5);
      expect(lane.len).toBeGreaterThan(250);
      expect(lane.len).toBeLessThan(500);
    }
    expect(level.boat).toBeNull();
    expect(level.pads.length).toBeGreaterThanOrEqual(4);
    expect(level.pads.length).toBeLessThanOrEqual(7);
    for (const li of [0, 1]) expect(level.pads.some((p) => p[3] === li)).toBe(true); // each street can be defended
  });
  it('follows the street graph without jumps', () => {
    for (const lane of level.lanes) for (let i = 0; i + 1 < lane.pts.length; i++) expect(metres(lane.pts[i], lane.pts[i + 1])).toBeLessThan(260);
  });
  it('knows where the station front is', () => {
    expect(level.landmark && level.landmark.width).toBeGreaterThan(250); // the station is about 300 m wide
    expect(metres(level.landmark!.front, level.start.ll)).toBeLessThan(200);
  });
  it('puts every build spot beside a route, never on it', () => padsBesideRoutes(level));
  it('swaps the map blocks of the landmark for the game model without losing the neighbours', () => {
    const lm = level.landmark!;
    expect(lm.hide.length).toBeGreaterThan(5);
    expect(new Set(lm.hide).size).toBe(lm.hide.length);
    expect(lm.cover.length).toBeGreaterThan(0);
    expect(lm.keep.length).toBeLessThan(200); // a feature shared with half the city must stay on the map
    for (const b of lm.keep) { expect(b.h).toBeGreaterThan(0); expect(b.rings[0].length).toBeGreaterThan(3); }
  });
});

describe('the Singel level (later in the campaign)', () => {
  it('sends three routes from the station to three different bridges on the first ring', () => {
    expect(singel.lanes.map((l) => l.goal)).toEqual(['Torensluis', 'Haarlemmersluis', 'Raadhuisstraat']);
    for (const lane of singel.lanes) {
      expect(lane.len).toBeGreaterThan(400);
      expect(lane.len).toBeLessThan(1500);
    }
    const ends = singel.lanes.map((l) => l.pts[l.pts.length - 1]);
    expect(metres(ends[0], ends[1])).toBeGreaterThan(150);
    expect(metres(ends[0], ends[2])).toBeGreaterThan(100);
  });
  it('has a boat route along the ring and plenty of build spots beside the routes', () => {
    expect(singel.boat && singel.boat.len).toBeGreaterThan(600);
    expect(singel.pads.length).toBeGreaterThanOrEqual(20);
    padsBesideRoutes(singel);
  });
});

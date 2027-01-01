import { ringPath } from "./ring";
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { type Atlas, decode } from "./atlas";
import { progressAt, scrollFor } from "./progress";
import { keyStep, startNav } from "./nav";
import { borderSentence, countySentence, placeSentence, search } from "./text";
import { readUrl, writeUrl } from "./url";
import { buildScene, frameAt, nearest } from "./scene";

const atlas = JSON.parse(readFileSync(new URL("../../src/countypeak/data/atlas.json", import.meta.url), "utf8")) as Atlas;
const model = decode(atlas);
const county = (fips: string) => model.counties[model.index.get(fips)!];

describe("one county, one mark", () => {
  for (const width of ["wide", "narrow"] as const) {
    const scene = buildScene(model, width);
    it(`takes 50 counties through all three shapes and back (${width})`, () => {
      const chosen = Array.from({ length: 50 }, (_, k) => k * 62);
      const start = frameAt(scene, 0);
      const before = chosen.map((i) => start.outline(i));
      for (const p of [0.3, 0.7, 1, 1.5, 2, 1.5, 1, 0.5, 0]) {
        const now = frameAt(scene, p);
        expect(now.count).toBe(3143);
        for (const i of chosen) expect(now.outline(i).every(Number.isFinite)).toBe(true);
      }
      const after = frameAt(scene, 0);
      chosen.forEach((i, k) => expect(after.outline(i)).toEqual(before[k]));
    });

    it(`starts on the true outline and ends as a dot, with no jump on the way (${width})`, () => {
      for (const i of [0, 700, 1900, 3000]) {
        const ring = model.counties[i].rings[0];
        const first = frameAt(scene, 0).outline(i);
        expect(first.length).toBeGreaterThanOrEqual(ring.length);
        const dot = frameAt(scene, 1);
        const { x, y, r } = dot.mark(i);
        const points = dot.outline(i);
        for (let v = 0; v < points.length; v += 2) expect(Math.hypot(points[v] - x, points[v + 1] - y)).toBeCloseTo(r, 3);
        for (const edge of [0.001, 0.999]) {
          const near = frameAt(scene, edge).outline(i);
          const rest = frameAt(scene, Math.round(edge)).outline(i);
          near.forEach((value, v) => expect(Math.abs(value - rest[v])).toBeLessThan(1));
        }
      }
    });
  }

  it("takes the county nearest a touch", () => {
    const scene = buildScene(model, "narrow");
    for (const p of [0, 1, 2]) {
      const i = model.index.get("06037")!;
      const { x, y } = frameAt(scene, p).mark(i);
      expect(nearest(scene, p, x, y)).toBe(i);
    }
  });
});

describe("words", () => {
  it("says when a county was largest and what it has now", () => {
    expect(countySentence(county("20089"))).toBe(
      "Jewell County, Kansas had the most people in 1900 or before: 19,420. In 2020 it had 2,932.");
    expect(countySentence(county("29510"))).toBe(
      "St. Louis city, Missouri had the most people in 1950: 856,796. In 2020 it had 301,578.");
    expect(countySentence(county("06037"))).toContain("That is its largest count yet.");
    expect(countySentence(county("11001"))).toMatch(/^District of Columbia had/);
  });

  it("gives a county its place among the others", () => {
    expect(placeSentence(model, county("06037"))).toContain("1st of 3,143 by people in 2020");
  });

  it("warns where the largest count came before a border change", () => {
    const moved = model.counties.find((c) => c.since !== null && c.top < c.since)!;
    expect(borderSentence(moved)).toMatch(/borders/);
    expect(borderSentence(county("20089"))).toBe("");
  });

  it("never prints a missing value", () => {
    for (const c of model.counties) {
      const words = [countySentence(c), placeSentence(model, c), borderSentence(c)].join(" ");
      expect(words).not.toMatch(/null|undefined|NaN/);
    }
  });

  it("finds a county by name, with or without its state", () => {
    expect(model.counties[search(model, "jewell")[0]].fips).toBe("20089");
    expect(model.counties[search(model, "cook, ill")[0]].fips).toBe("17031");
    expect(search(model, "zzzz")).toEqual([]);
    expect(search(model, " ")).toEqual([]);
  });
});

describe("without a mouse", () => {
  it("walks states, goes into counties and comes out", () => {
    let nav = startNav();
    nav = keyStep(model, nav, "ArrowRight").nav;
    expect(nav).toMatchObject({ level: "state", state: 0 });
    nav = keyStep(model, nav, "ArrowRight").nav;
    expect(nav.state).toBe(1);
    nav = keyStep(model, nav, "Enter").nav;
    expect(nav).toMatchObject({ level: "county", state: 1, place: 0 });
    const chosen = keyStep(model, nav, "Enter").choose!;
    expect(model.counties[chosen].state).toBe(model.states[1]);
    nav = keyStep(model, nav, "Escape").nav;
    expect(nav.level).toBe("state");
    expect(keyStep(model, nav, "Escape").nav.level).toBe("idle");
    expect(keyStep(model, startNav(), "Tab").handled).toBe(false);
  });
});

describe("the address", () => {
  it("keeps the county and the step", () => {
    const view = { county: "20089", step: 2, decade: 1950, state: "Kansas" };
    expect(readUrl(model, writeUrl(view))).toEqual(view);
  });

  it("drops what it does not know", () => {
    expect(readUrl(model, "?county=99999&step=9&decade=1955&state=Narnia")).toEqual(
      { county: null, step: 0, decade: null, state: null });
  });
});

describe("shapes hang on the scroll position", () => {
  it("rests on each shape and moves between them", () => {
    expect(progressAt(0, 800)).toBe(0);
    for (const step of [0, 1, 2]) expect(progressAt(scrollFor(step, 800), 800)).toBe(step);
    expect(progressAt(99999, 800)).toBe(2);
    let last = 0;
    for (let y = 0; y <= 2400; y += 20) {
      expect(progressAt(y, 800)).toBeGreaterThanOrEqual(last);
      last = progressAt(y, 800);
    }
  });
});

describe("the ring", () => {
  const ends = (d: string) => d.replace("Z", "").split(/[MA]/).filter(Boolean).map((part) => part.trim().split(" ").pop()!);

  it("never draws an arc that ends where it began", () => {
    for (const [x, y] of [[631.2, 178.8], [183.6, 424.7], [0.04, 0.05]]) for (const open of [false, true]) {
      const points = ends(ringPath(x, y, 9, open));
      expect(points).toHaveLength(3);
      expect(points[1]).not.toBe(points[0]);
      expect(points[2]).not.toBe(points[1]);
    }
  });
});

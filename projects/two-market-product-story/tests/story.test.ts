import { describe, expect, it } from "vitest";
import de from "../src/markets/de.json";
import us from "../src/markets/us.json";
import { keepSpot, scenePosition, scrollFor, shapeOf, spoken, turn } from "../src/story";

const tops = [0, 1000, 2000, 3000];

describe("scroll stays the visitor's", () => {
  it("maps scroll position to a scene, the same both ways", () => {
    const ys = [0, 200, 650, 1000, 1700, 2500, 3000, 9000, -50];
    const down = ys.map((y) => scenePosition(y, tops, true));
    const up = [...ys].reverse().map((y) => scenePosition(y, tops, true)).reverse();
    expect(down).toEqual(up);
    expect(down[0]).toBe(0);
    expect(down[3]).toBe(1);
    expect(down[7]).toBe(3);
    expect(down[8]).toBe(0);
  });

  it("holds each scene at its start, then moves without jumps", () => {
    expect(scenePosition(1200, tops, true)).toBe(1);
    let last = 0;
    for (let y = 0; y <= 3000; y += 10) {
      const p = scenePosition(y, tops, true);
      expect(p).toBeGreaterThanOrEqual(last);
      expect(p - last).toBeLessThan(0.05);
      last = p;
    }
  });

  it("shows only whole scenes with motion off", () => {
    for (let y = 0; y <= 3000; y += 70) expect(Number.isInteger(scenePosition(y, tops, false))).toBe(true);
  });

  it("keeps the same spot when the layout changes", () => {
    const spot = keepSpot(1250, tops);
    expect(scrollFor(spot, [0, 600, 1200, 1800])).toBe(750);
    expect(scrollFor(keepSpot(3100, tops), tops)).toBe(3100);
  });
});

describe("turning", () => {
  it("wraps all the way round in both directions", () => {
    expect(turn(315, 45)).toBe(0);
    expect(turn(0, -45)).toBe(315);
  });

  it("says where you are in words", () => {
    expect(spoken(0, us)).toBe("Front");
    expect(spoken(90, us)).toBe("Left side, 90 degrees");
    expect(spoken(180, us)).toBe("Back, 180 degrees");
    expect(spoken(270, de)).toBe("Rechte Seite, 270 Grad");
    expect(spoken(45, us)).toBe("45 degrees");
  });
});

it("picks a composition for phone, upright tablet and desktop", () => {
  expect([390 / 740, 375 / 563, 768 / 968, 1024 / 712, 1.6].map(shapeOf)).toEqual(["tall", "tall", "mid", "wide", "wide"]);
});

import cases from "./pyset-cases.json";
import { PairSet } from "../lib/engine/pyset";
import { fixed, pyRound } from "../lib/engine/pyfmt";

describe("Python set order", () => {
  it.each(cases.map((c, i) => [i, c] as const))("lists case %i in the order CPython does", (_i, c) => {
    const s = new PairSet();
    for (const [a, b] of c.ins) s.add(a, b);
    expect(s.items()).toEqual(c.out);
    expect(s.size).toBe(c.out.length);
  });

  it("ignores a repeated pair", () => {
    const s = new PairSet();
    s.add(1, 2);
    s.add(1, 2);
    expect(s.size).toBe(1);
  });
});

describe("Python rounding", () => {
  it("rounds an exact tie to the even digit, as round() does", () => {
    expect(pyRound(0.125, 2)).toBe(0.12);
    expect(pyRound(0.375, 2)).toBe(0.38);
    expect(pyRound(0.0625, 3)).toBe(0.062);
    expect(pyRound(0.84375, 4)).toBe(0.8438);
    expect(fixed(0.125, 2)).toBe("0.12");
  });

  it("rounds everything else to the nearest digit", () => {
    expect(pyRound(0.9375, 4)).toBe(0.9375);
    expect(pyRound(2 / 3, 3)).toBe(0.667);
    expect(fixed(0.905, 2)).toBe("0.91");
  });
});

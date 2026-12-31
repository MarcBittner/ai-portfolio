import { describe, expect, test } from "vitest";
import { dataset } from "./data";
import { derive } from "./expr";
import { differences, envelope, formatTime, oddOneOut, range, type Channel } from "./signal";
import { decodeView, encodeView, type View } from "./view";

const make = (id: string, data: number[], dt = 1): Channel => ({ id, name: id, unit: "bar", dt, values: Float32Array.from(data) });

describe("decimation", () => {
  const data = Array.from({ length: 5000 }, (_, i) => Math.sin(i / 50));
  data[3333] = 99;
  const c = make("c", data);

  test("block minima and maxima equal a plain scan for any window", () => {
    for (const [from, to] of [[0, 5000], [7, 9], [63, 4097], [3000, 3334], [4999, 6000]]) {
      const part = Array.from(c.values.slice(from, to));
      expect(range(c, from, to)).toEqual([Math.min(...part), Math.max(...part)]);
    }
  });

  test("a one-sample spike survives drawing 5,000 samples in 100 columns", () => {
    const cols = envelope(c, 0, 5000, 100);
    expect(cols).toHaveLength(100);
    expect(Math.max(...cols.map((x) => x.max))).toBe(99);
  });
});

describe("derived channels", () => {
  const chans = [make("a", [1, 2, 4, 7], 0.5), make("b", [1, 1, 1, 1], 0.5), make("slow", [1, 2], 1)];

  test("arithmetic, precedence and functions", () => {
    expect(Array.from(derive("a - b * 2", chans).values)).toEqual([-1, 0, 2, 5]);
    expect(Array.from(derive("deriv(a)", chans).values)).toEqual([2, 2, 4, 6]);
    expect(Array.from(derive("mavg(a, 1)", chans).values)).toEqual([1, 1.5, 3, 5.5]);
  });

  test("a wrong formula names what and where", () => {
    expect(() => derive("a - nope", chans)).toThrow('No channel called "nope" (character 5)');
    expect(() => derive("a + slow", chans)).toThrow("another sample rate");
    expect(() => derive("alert(a)", chans)).toThrow('No function called "alert"');
    expect(() => derive("(".repeat(80) + "a", chans)).toThrow("nested too deeply");
    expect(() => derive("2 + 2", chans)).toThrow("Name at least one channel");
  });
});

describe("comparing runs", () => {
  test("the slow valve in run 15 is the first difference once aligned on the command", () => {
    const [now, ref] = dataset("firing").runs;
    const shift = now.marks[1].t - ref.marks[1].t;
    const found = differences(now.channels, ref.channels, shift);
    expect(found[0].id).toBe("valve_pos");
    expect(found[0].first).toBeGreaterThan(3);
    expect(found[0].first).toBeLessThan(3.4);
    expect(found.map((d) => d.id)).not.toContain("valve_cmd");
  });

  test("identical runs differ nowhere", () => {
    const run = [make("a", [1, 5, 9])];
    expect(differences(run, run, 0)).toEqual([]);
  });

  test("the one bad gauge is found among 2,000", () => {
    const odd = oddOneOut(dataset("array").runs[0].channels);
    expect(odd.channel.id).toBe("sg_1337");
    expect(odd.at).toBeGreaterThanOrEqual(14.2);
    expect(odd.at).toBeLessThan(14.6);
  });
});

test("time labels follow the span, from nanoseconds to years", () => {
  expect(formatTime(11.2e-6, 20e-9)).toBe("11200.0 ns");
  expect(formatTime(31_557_600, 3 * 31_557_600)).toBe("1.00 y");
});

test("a shared link round-trips and a damaged one is refused", () => {
  const v: View = { set: "firing", run: 0, compare: true, align: "Valve command", panels: [["p_chamber"]], derived: [{ id: "d1", expr: "p_inlet - p_chamber" }], t0: 2, t1: 6 };
  expect(decodeView("#" + encodeView(v))).toEqual(v);
  for (const bad of ["#%E0%A4%A", "#{}", "#" + encodeView({ ...v, t1: 1 }), "#" + encodeView({ ...v, set: "x" as View["set"] })]) expect(decodeView(bad)).toBeNull();
});

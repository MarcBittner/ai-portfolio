import { describe, expect, it } from "vitest";
import { cleanReadsNeeded, decide, evidenceOf, lowerBound, spotSample, upperBound } from "./rules";
import { SETTINGS } from "./sample";
import type { Read, Stream } from "./types";

const stream = (s: Partial<Stream> = {}): Stream => ({
  id: "s", partner: "P", letter: "Interview", language: "Spanish", stakes: "action", volume: 100, readMin: 6, handMin: 30,
  fixed: 0, templateHours: 0, version: "B", unread: 0, ...s,
});
const read = (r: Partial<Read>): Read => ({ stream: "s", date: "2027-02-01", version: "B", reviewer: "R1", qualified: true, letters: 0, serious: 0, note: "", ...r });

describe("how many errors could still hide", () => {
  // Published attribute sampling tables: 59/93/124 letters for 5% and 149/236/313 for 2%, at 95% confidence.
  it.each([[0, 59, 0.05], [1, 93, 0.05], [2, 124, 0.05], [0, 149, 0.02], [1, 236, 0.02], [2, 313, 0.02]])(
    "%i serious errors in %i letters is just enough for %f", (e, n, limit) => {
      expect(upperBound(e, n)).toBeLessThanOrEqual(limit);
      expect(upperBound(e, n - 1)).toBeGreaterThan(limit);
    });
  it("knows nothing without reads, and everything is possible when all were wrong", () => {
    expect(upperBound(0, 0)).toBe(1);
    expect(lowerBound(0, 0)).toBe(0);
    expect(upperBound(5, 5)).toBe(1);
  });
  // With all n wrong the lower bound is 0.05^(1/n): 0.05^(1/2) = 0.2236.
  it("lower bound", () => expect(lowerBound(2, 2)).toBeCloseTo(0.2236, 4));
  it("stays finite for large logs", () => expect(upperBound(300, 100_000)).toBeGreaterThan(0.003));
  it("counts the clean reads still needed", () => {
    expect(cleanReadsNeeded(0, 30, 0.02)).toBe(119);
    expect(cleanReadsNeeded(1, 120, 0.02)).toBe(116);
    expect(cleanReadsNeeded(0, 200, 0.02)).toBe(0);
  });
  // 0.9^29 = 0.047 and 0.9^28 = 0.052, so 29 letters find a 1-in-10 fault with 95% certainty.
  it("spot check size", () => { expect(spotSample(260)).toBe(29); expect(spotSample(12)).toBe(12); });
});

describe("looking at the log again and again", () => {
  /** Exact chance that a letter with the true error share p passes at least once when the log is checked each week. */
  function everPasses(p: number, limit: number, perWeek: number, weeks: number): number {
    const pick = Array.from({ length: perWeek + 1 }, (_, k) => {
      let c = 1;
      for (let i = 0; i < k; i++) c = (c * (perWeek - i)) / (i + 1);
      return c * p ** k * (1 - p) ** (perWeek - k);
    });
    let open = [1];
    let passed = 0;
    for (let w = 1; w <= weeks; w++) {
      const next = Array<number>(open.length + perWeek).fill(0);
      open.forEach((a, e) => pick.forEach((b, k) => { next[e + k] += a * b; }));
      for (let e = 0; e < next.length; e++) if (next[e] && upperBound(e, w * perWeek) <= limit) { passed += next[e]; next[e] = 0; }
      while (next.length > 1 && next[next.length - 1] < 1e-12) next.pop();
      open = next;
    }
    return passed;
  }
  it("one look lets a letter at the limit pass about 1 time in 20, a year of weekly looks about 18 in 100", () => {
    expect(everPasses(0.02, 0.02, 149, 1)).toBeCloseTo(0.049, 3);
    const year = everPasses(0.02, 0.02, 30, 52);
    expect(year).toBeCloseTo(0.18, 3);
  });
});

describe("which reads count", () => {
  it("drops reads of an earlier version and by people without a language test", () => {
    const e = evidenceOf(stream(), [read({ letters: 40 }), read({ letters: 200, version: "A" }), read({ letters: 80, qualified: false, serious: 0 })]);
    expect(e).toMatchObject({ counted: 40, oldVersion: 200, unqualified: 80 });
  });
  it("still counts a serious error an unqualified reader found", () => {
    expect(evidenceOf(stream(), [read({ letters: 80, qualified: false, serious: 1 })])).toMatchObject({ counted: 1, serious: 1, unqualified: 79 });
  });
});

describe("the decision", () => {
  const of = (s: Partial<Stream>, reads: Partial<Read>[], open = false) =>
    decide(stream(s), reads.map(read), SETTINGS, open ? [{ stream: "s", what: "Wrong date", version: "B", toReread: 9, found: null }] : []);
  it("spot check once enough clean letters were read", () => {
    expect(of({}, [{ letters: 148 }]).verdict).toBe("read");
    expect(of({}, [{ letters: 149 }]).verdict).toBe("spot");
  });
  it("one serious error raises the bar from 149 to 236", () => {
    const d = of({}, [{ letters: 149, serious: 1 }]);
    expect([d.verdict, d.missing]).toEqual(["read", 87]);
  });
  it("letters about rights are read by a person whatever the log says", () => {
    const d = of({ stakes: "rights" }, [{ letters: 5000 }]);
    expect([d.verdict, d.missing]).toEqual(["read", null]);
  });
  it("a new version starts at zero", () => {
    expect(of({ version: "C" }, [{ letters: 400 }])).toMatchObject({ verdict: "read", missing: 149 });
  });
  // 14 wrong in 60: at least 14.7% are wrong with 95% confidence, above the stop line of 10%. 6 in 60 is not proof.
  it("stops drafts that are proven bad, for every kind of letter", () => {
    expect(of({ stakes: "rights" }, [{ letters: 60, serious: 14 }]).verdict).toBe("hand");
    expect(of({}, [{ letters: 60, serious: 6 }]).verdict).toBe("read");
  });
  it("an open error stops the stream even with a perfect log", () => {
    expect(of({}, [{ letters: 900 }], true).verdict).toBe("stopped");
  });
});

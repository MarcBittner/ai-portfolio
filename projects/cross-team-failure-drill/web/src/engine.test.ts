import { describe, expect, it } from "vitest";
import { parseDesign, toYaml, type Design } from "./design";
import type { Mode } from "./engine";
import { ownReviews, review, roomFor } from "./rules";
import { SAMPLE } from "./sample";
import { call, design, randomDesign, sample, svc } from "./testing";
import { play } from "./trace";

const drill = (d: Design, leaf: string, mode: Mode) => review(d).results.find((r) => r.drill.leaf === leaf && r.drill.mode === mode)!;
const rules = (d: Design, leaf: string, mode: Mode) => drill(d, leaf, mode).findings.map((f) => f.rule);

describe("worked by hand", () => {
  it("multiplies retries across layers: 2 x 3 = 6 calls", () => {
    const d = design([svc("a", { calls: [call("b", 5000, 2)] }), svc("b", { calls: [call("x", 1000, 3)] }), svc("x", { p99_ms: 100, capacity_rps: 5 })]);
    const r = drill(d, "x", "hang");
    // b spends 3 x 1000 and errors in time, so a tries again: 6000 in all.
    expect([r.out.dur, r.out.st, r.out.calls]).toEqual([6000, 2, [6]]);
    expect(r.findings.map((f) => f.rule)).toEqual(["answer", "capacity"]);
  });

  it("doubles the pause between tries: 100 + 200", () => {
    const d = design([svc("a", { work_ms: 10, calls: [call("x", 1000, 3, { backoff_ms: 100 })] }), svc("x", { p99_ms: 100, error_ms: 5 })]);
    expect(drill(d, "x", "error").out.dur).toBe(10 + 5 + 100 + 5 + 200 + 5);
    expect(drill(d, "x", "blip").out).toMatchObject({ dur: 10 + 5 + 100 + 100, st: 0 });
  });

  it("finds a fallback that is live but never reached, because the caller has gone", () => {
    const build = (outer: number) => design([
      svc("a", { calls: [call("b", outer, 1)] }),
      svc("b", { calls: [call("x", 1000, 3, { fallback: { gives: "f", ms: 50, live: true } })] }), svc("x", { p99_ms: 100 })]);
    expect(drill(build(3049), "x", "hang").out).toMatchObject({ dur: 3049, st: 2 });
    expect(drill(build(3050), "x", "hang").out).toMatchObject({ dur: 3050, st: 1 });
  });

  it("does not count a fallback under the evaluation floor as an answer", () => {
    const build = (floor: number) => design([svc("a", { calls: [call("x", 1000, 1, { fallback: { gives: "small", ms: 50, eval_pct: 84, live: true } })] }), svc("x", { p99_ms: 100 })], { eval_floor_pct: floor });
    expect(drill(build(84), "x", "hang").out.st).toBe(1);
    expect(rules(build(85), "x", "hang")).toContain("answer");
  });

  it("orders twice when one team's vendor is slow and another team's step already ran", () => {
    const build = (outerKey: boolean, innerKey: boolean, dedupes: boolean) => design([
      svc("a", { calls: [call("b", 2000, 2, { forwards_key: outerKey })] }),
      svc("b", { calls: [call("buy", 1000, 1, { forwards_key: innerKey }), call("x", 1500, 1)] }),
      svc("buy", { p99_ms: 100, effect: "order", dedupes }), svc("x", { p99_ms: 100 })]);
    const times = (d: Design) => { const o = drill(d, "x", "hang").out; return o.same[0] + o.fresh[0]; };
    expect(times(build(false, false, true))).toBe(2);
    expect(times(build(false, true, true))).toBe(2); // the key is new each time b is called
    expect(times(build(true, false, true))).toBe(2); // the key stops at b
    expect(times(build(true, true, false))).toBe(2); // the vendor ignores it
    expect(times(build(true, true, true))).toBe(1);
  });

  it("bills an order once per key and a model call every time", () => {
    const d = design([svc("a", { calls: [call("x", 1000, 3, { forwards_key: true })] }), svc("x", { p99_ms: 100, cost_usd: 2, effect: "order", dedupes: true })]);
    expect(drill(d, "x", "hang").cost).toBe(2);
    d.services[1].effect = "";
    expect(drill(d, "x", "hang").cost).toBe(6);
    expect(drill(d, "x", "blip").cost).toBe(2);
    expect(drill(d, "x", "error").cost).toBe(0);
  });

  it("lets parallel calls overlap and fails at the first one left without an answer", () => {
    const d = design([svc("a", { calls: [call("x", 1000, 1), call("y", 3000, 1, { parallel: true })] }), svc("x", { p99_ms: 200 }), svc("y", { p99_ms: 700 })]);
    expect(drill(d, "", "healthy").out.dur).toBe(700);
    expect(drill(d, "x", "hang").out).toMatchObject({ dur: 1000, st: 2, calls: [1, 1] });
  });

  it("asks for one retry somewhere, and for room above the normal time", () => {
    const d = design([svc("a", { calls: [call("x", 1000, 1, { fallback: { gives: "f", ms: 1, live: true } })] }), svc("x", { p99_ms: 950 })]);
    expect(rules(d, "x", "blip")).toEqual(["blip"]);
    expect(rules(d, "", "healthy")).toEqual(["normal"]);
    expect([roomFor(950), roomFor(1000), roomFor(6000)]).toEqual([1100, 1100, 6600]);
  });
});

describe("the sample", () => {
  it("passes every team's own review and fails together", () => {
    const d = sample();
    expect(ownReviews(d).flatMap((o) => o.problems)).toEqual([]);
    // Agent 160 ms in, waits 3270 for the search and 10000 + 500 + 10000 for the gateway: 23860, past the 20000 of order-api.
    // So order-api tries twice (60 + 20000 + 500 + 20000 = 40560), past the 30000 of the portal: 40 + 30000 + 500 + 30000.
    const r = drill(d, "model-provider", "hang");
    expect(r.out).toMatchObject({ dur: 60_540, st: 2 });
    const search = review(d).model.leaves.findIndex((l) => l.name === "county-search");
    expect(r.out.same[search] + r.out.fresh[search]).toBe(4);
    expect(review(d).failed).toBe(3);
  });
});

describe("two implementations", () => {
  it("agree on 1500 random designs: time, status, calls, repeats and cost", () => {
    let hard = 0;
    for (let seed = 1; seed <= 1500; seed++) {
      const d = randomDesign(seed), r = review(d);
      for (const x of r.results) {
        const t = play(d, x.drill), where = `seed ${seed} ${x.drill.leaf} ${x.drill.mode}`;
        expect([t.end, t.status], where).toEqual([x.out.dur, x.out.st]);
        r.model.leaves.forEach((l, i) => {
          expect(t.calls.get(l.name) ?? 0, where).toBe(x.out.calls[i]);
          expect(t.effects.get(l.name) ?? 0, where).toBe(x.out.same[i] + x.out.fresh[i]);
        });
        if (x.findings.length) hard++;
      }
    }
    expect(hard).toBeGreaterThan(1000);
  });
});

describe("the design file", () => {
  it("survives being written and read again", () => {
    for (const d of [sample(), ...[1, 2, 3, 4, 5].map((n) => randomDesign(n))]) {
      const again = parseDesign(toYaml(d));
      expect(again.ok && review(again.design).results.map((r) => [r.out, r.cost])).toEqual(review(d).results.map((r) => [r.out, r.cost]));
    }
  });
  const problem = (from: string, to: string) => {
    const p = parseDesign(SAMPLE.replace(from, to));
    if (p.ok) throw new Error("expected a problem");
    return p.problems[0];
  };
  it("names the line and the mistake", () => {
    const line = (s: string) => SAMPLE.split("\n").findIndex((l) => l.includes(s)) + 1;
    expect(problem("attempts: 3", "retries: 3")).toMatchObject({ line: line("attempts: 3"), text: expect.stringContaining('"retries" is not a setting') });
    expect(problem("timeout_ms: 30000", "timeout_ms: 30s")).toMatchObject({ line: line("timeout_ms: 30000"), text: expect.stringContaining("must be a number") });
    expect(problem("- to: county-search", "- to: county").text).toContain("not described");
    expect(problem("- to: model-provider", "- to: order-api").text).toContain("in a circle: order-api to commitment-agent to model-gateway to order-api");
    expect(problem("entry: closing-portal", "entry: fee-quote").text).toContain("calls nothing");
    expect(problem("entry: closing-portal", "entry: order-api").text).toContain("never reached");
    expect(problem("journey:", "journey: [").text).toContain("Not valid YAML");
  });
  it("refuses junk without throwing", () => {
    for (const s of ["", "hello", "[]", "journey:\nservices:", "journey: 1\nservices: {a: }", "journey: {}\nservices: {a: {calls: []}}", "journey: {}\nservices: {a: {calls: [1]}}", "a: &a [*a]", "x".repeat(50_000)]) expect(parseDesign(s).ok, s.slice(0, 40)).toBe(false);
  });
});


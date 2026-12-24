import { describe, expect, it } from "vitest";
import { analyse } from "./core/analyse";
import { flaggedSooner } from "./core/claims";
import { check, template } from "./core/note";
import { parseLog, toCsv } from "./core/log";
import { countFrom, evaluate, makePlan } from "./core/plan";
import { settings as rules, studies } from "./core/fixtures";
import { LOG_END, sampleLog, SITES } from "./core/sample";
import { buildFacts, diagnosis, pct } from "./view";

const site = (id: string) => SITES.find((s) => s.id === id)!;
const run = (id: string, change = {}) => {
  const settings = { ...site(id).settings, ...change }, log = sampleLog(id), a = analyse(log, settings);
  return { settings, log, a, p: makePlan(a, settings, {}) };
};

describe("the sample trusts", () => {
  it.each(SITES.map((s) => s.id))("%s: the plan starts from the measured share, and its note passes the check", (id) => {
    const { settings, log, a, p } = run(id);
    expect(p.base).toBeCloseTo(a.usedShare, 10);
    expect(a.used + Object.values(a.lost).reduce((x, y) => x + y)).toBe(a.eligible);
    const facts = buildFacts(a, p, settings, flaggedSooner(log, settings));
    expect(check(template(facts), facts)).toEqual([]);
    expect(parseLog(toCsv(log))).toEqual({ studies: log, problems: [], refusal: "" });
  });

  it("give three different answers", () => {
    expect(SITES.map((s) => run(s.id).p.verdict)).toEqual(["reaches", "reaches", "already"]);
    expect(run("harrowfell").p.chosen.map((f) => f.kind)).toEqual(["route", "access"]);
    expect(run("saltmere").p.chosen.map((f) => f.kind)).toEqual(["display"]);
  });

  it("an earlier change freeze turns the first plan into one that must not be promised", () => {
    const { p } = run("harrowfell", { freezeFrom: site("harrowfell").settings.freezeFrom! - 8 });
    expect(p.verdict).toBe("short");
    expect(p.firstPass).not.toBeNull();
  });

  it("the later log shows the half-done routing change, and a second one finishes it", () => {
    const { settings, p } = run("harrowfell");
    const agree = (q: typeof p) => q.options.filter((o) => o.chosen).map(({ fix, lands }) => ({ fix, lands }));
    const first = agree(p), end = LOG_END + 28, log = sampleLog("harrowfell", end, first);
    expect(evaluate(first, log, settings).map((c) => [c.verdict, c.missed?.value])).toEqual([["part", "MOB-2"], ["worked", undefined]]);
    const again = makePlan(analyse(log, settings, countFrom(first, end)), settings, {});
    expect(again.verdict).toBe("short");
    expect(again.chosen.map((f) => f.segment?.value)).toContain("MOB-2");
    const both = [...first, ...agree(again)], last = sampleLog("harrowfell", end + 28, both);
    expect(evaluate(both, last, settings).filter((c) => c.fix.kind === "route").map((c) => c.verdict)).toEqual(["worked", "worked"]);
    expect(analyse(last, settings, countFrom(both, end + 28)).usedShare).toBeGreaterThan(settings.target);
  });

  it("a later log keeps the earlier studies as they were", () => {
    const early = sampleLog("saltmere"), late = sampleLog("saltmere", LOG_END + 28);
    expect(late.slice(0, early.length).map((s) => [s.id, s.acquired, s.result])).toEqual(early.map((s) => [s.id, s.acquired, s.result]));
  });
});

it("the first sentences name the cause, the start date and what training is worth", () => {
  const { a, p } = run("harrowfell");
  const text = diagnosis(a, p).join(" ");
  expect(text).toMatch(/"XR Chest mobile" never reached the AI. It began on 12 October 2026/);
  expect(text).toMatch(/T01 and T02 opened 0 of/);
  expect(text).toMatch(/training day would move use by \+/);
  expect(pct(a.supplierShare)).toBe("99.0%");
});

it("a log too short to quote says so before anything else", () => {
  const a = analyse(studies([99, {}]), rules());
  expect(diagnosis(a, makePlan(a, rules(), {}))[0]).toMatch(/^Only 99 eligible studies/);
});

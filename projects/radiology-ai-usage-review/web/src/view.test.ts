import { describe, expect, it } from "vitest";
import { analyse } from "./core/analyse";
import { flaggedSooner } from "./core/claims";
import { check, template } from "./core/note";
import { parseLog, toCsv } from "./core/log";
import { agree, countFrom, evaluate, makePlan } from "./core/plan";
import { settings as rules, studies } from "./core/fixtures";
import { LOG_END, sampleLog, SITES } from "./core/sample";
import { buildFacts, diagnosis, pct, soonerText, verdictText } from "./view";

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
    const end = LOG_END + 28, first = agree([], p, LOG_END), log = sampleLog("harrowfell", end, first);
    expect(evaluate(first, log, settings).map((c) => [c.verdict, c.missed?.value])).toEqual([["part", "MOB-2"], ["worked", undefined]]);
    const again = makePlan(analyse(log, settings, countFrom(first, end)), settings, {});
    expect(again.verdict).toBe("short");
    expect(again.chosen.map((f) => f.segment?.value)).toContain("MOB-2");
    const both = agree(first, again, end), last = sampleLog("harrowfell", end + 28, both);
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
  expect(text).toMatch(/Training alone would add 1.7 points/);
  expect(pct(a.supplierShare)).toBe("99.0%");
});

it("a log too short to quote says so before anything else", () => {
  const a = analyse(studies([99, {}]), rules());
  expect(diagnosis(a, makePlan(a, rules(), {}))[0]).toMatch(/^Only 99 eligible studies/);
});

it("does not say that every late result was late because of the AI", () => {
  const { a, p } = run("saltmere");
  expect([a.lost.late, a.late.slowAi]).toEqual([46, 33]);
  expect(diagnosis(a, p).join(" ")).toMatch(/33 results came back too late, and would have been in time at the promised speed/);
});

it("names the ruled-out fix when only that one would reach the target", () => {
  const { settings, a } = run("harrowfell");
  const p = makePlan(a, settings, { "not_opened:access": { ruledOut: true } });
  expect(verdictText(p, settings).body).toMatch(/fix you ruled out/);
  expect(verdictText(p, settings).body).not.toMatch(/every fix/);
});

describe("the sentence on flagged studies", () => {
  const group = { source: "GP", flagged: 30, unflagged: 90, flaggedHours: 12, unflaggedHours: 10, enough: true };
  const base = { groups: [group], from: 0, to: 9, rawFlagged: 12, rawUnflagged: 10, rawSaving: -0.2, saving: -0.2, chance: 1, holds: false };
  it("says later when they are later, and blames no department that is not in the log", () => {
    expect(soonerText(base)).toMatch(/20.0% later/);
    expect(soonerText(base)).not.toMatch(/\b0\.0%|[Ee]mergency/);
  });
  it("names the source that is flagged more and reported first", () => {
    const { log, settings } = run("harrowfell");
    expect(soonerText(flaggedSooner(log, settings))).toMatch(/ED studies are flagged most often and reported first anyway/);
  });
});

it("the numbers in the README are the numbers on the screen", () => {
  const { settings, log, a, p } = run("harrowfell"), text = (q: typeof p, s = settings) => `${verdictText(q, s).title} ${verdictText(q, s).body}`;
  expect([a.supplierShare, a.usedShare, settings.target].map(pct)).toEqual(["99.0%", "50.2%", "75.0%"]);
  expect(a.causes[0]).toMatchObject({ lost: 219, segment: { value: "XR Chest mobile" }, onset: { kind: "first_seen" } });
  const early = run("harrowfell", { freezeFrom: settings.freezeFrom! - 8 });
  expect(text(early.p, early.settings)).toMatch(/^Do not promise 75.0% for 15 January 2027 .* would pass is 24 January 2027\.$/);
  const agreed = agree([], p, LOG_END), end = LOG_END + 28;
  expect(pct(analyse(sampleLog("harrowfell", end, agreed), settings, countFrom(agreed, end)).usedShare)).toBe("71.2%");
  const s = flaggedSooner(log, settings);
  expect([s.rawSaving, s.saving].map(pct)).toEqual(["72.7%", "0.5%"]);
});

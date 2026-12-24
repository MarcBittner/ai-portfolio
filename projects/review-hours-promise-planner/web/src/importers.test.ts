import { describe, expect, it } from "vitest";
import { exportPlan, parsePlan, readChanges, readReviews } from "./importers";
import { sample } from "./sample";

const csv = `id,title,author,area,risk,lines,promise,missing,waited
51,"Search, by postcode",Lena,Search,high,220,Faster search,tests+run,3
52,Fix typo,Omar,Search,low,12,,,0`;

describe("CSV of open changes", () => {
  it("starts a new team from the paste", () => {
    const r = readChanges(csv, sample(), true);
    if (!r.ok) throw new Error(r.errors.join());
    expect(r.plan.changes).toMatchObject([
      { id: "51", title: "Search, by postcode", area: "Search", risk: "high", lines: 220, missing: ["tests", "run"], waited: 3 },
      { id: "52", promise: null, missing: [] },
    ]);
    expect(r.plan.people.map((p) => p.name)).toEqual(["Lena", "Omar"]);
    expect(r.plan.promises).toMatchObject([{ name: "Faster search", due: 4, must: true }]);
    expect(r.plan.repairs).toEqual([]);
    expect(r.plan.reviews).toEqual([]);
    expect(r.notes.join(" ")).toContain("tick who may approve");
  });
  it("keeps the team when asked, matching names without regard to case", () => {
    const r = readChanges(csv.replace("Lena", "INES"), sample(), false);
    if (!r.ok) throw new Error();
    expect(r.plan.changes[0].author).toBe("ines");
    expect(r.plan.people).toHaveLength(7);
    expect(r.plan.repairs).toHaveLength(1);
  });
  it("names every bad line and imports nothing", () => {
    const r = readChanges("id,title,author,area,risk,lines\n1,a,Lena,Search,huge,10\n2,b,,Search,low,-4\n1,c,Lena,Search,low,x", sample(), true);
    expect(r.ok).toBe(false);
    if (r.ok) return;
    expect(r.errors).toEqual([
      'Line 2: risk "huge" is not low, medium or high',
      "Line 3: author is empty", "Line 3: lines must be a whole number from 1 to 100000",
      "Line 4: change 1 appears twice", "Line 4: lines must be a whole number from 1 to 100000",
    ]);
  });
  it("refuses an empty paste, a missing column and an open quote", () => {
    expect(readChanges("  ", sample(), true)).toMatchObject({ ok: false });
    expect(readChanges("id,title\n1,a", sample(), true)).toMatchObject({ ok: false, errors: ["Missing columns: author, area, risk, lines"] });
    expect(readChanges('id,title,author,area,risk,lines\n1,"a,b,c,low,3', sample(), true)).toMatchObject({ ok: false, errors: ["A quoted value is never closed"] });
  });
});

describe("JSON from gh pr list", () => {
  const pr = (over = {}) => ({ number: 7, title: "Cache tiles", author: { login: "lena" }, additions: 200, deletions: 50,
    labels: [{ name: "area:Maps" }, { name: "risk:high" }, { name: "promise:Offline maps" }], createdAt: "2030-01-01T08:00:00Z", ...over });
  const now = new Date("2030-01-04T09:00:00Z");
  it("reads size, labels and age, and says what it assumed", () => {
    const r = readChanges(JSON.stringify([pr(), pr({ number: 8, labels: [] }), pr({ number: 9, isDraft: true })]), sample(), true, now);
    if (!r.ok) throw new Error(r.errors.join());
    expect(r.plan.changes).toMatchObject([
      { id: "7", author: "lena", area: "Maps", risk: "high", lines: 250, waited: 3, missing: [] },
      { id: "8", area: "Unsorted", risk: "medium", promise: null },
    ]);
    const notes = r.notes.join(" ");
    expect(notes).toContain("1 draft left out");
    expect(notes).toContain("1 change without an area label");
    expect(notes).toContain("No evidence labels");
  });
  it("uses evidence labels once anyone uses them", () => {
    const r = readChanges(JSON.stringify([pr({ labels: [{ name: "evidence:tests" }] }), pr({ number: 8 })]), sample(), true, now);
    if (!r.ok) throw new Error();
    expect(r.plan.changes.map((c) => c.missing)).toEqual([["plan", "run"], ["plan", "tests", "run"]]);
  });
  it("reports broken JSON and wrong shapes in words", () => {
    expect(readChanges("[{", sample(), true)).toMatchObject({ ok: false, errors: ["This is not valid JSON"] });
    expect(readChanges('[{"number":1}]', sample(), true)).toMatchObject({ ok: false });
    expect(readChanges("[null, 3]", sample(), true)).toMatchObject({ ok: false });
  });
});

describe("review log", () => {
  it("replaces last week's reviews for known people only", () => {
    const head = "reviewer,change,area,risk,lines,minutes,escaped\n";
    const r = readReviews(`${head}Ines,501,Dispatch,high,200,60,yes`, sample());
    expect(r.ok && r.plan.reviews).toMatchObject([{ reviewer: "ines", minutes: 60, escaped: true }]);
    expect(readReviews(`${head}Zed,501,Dispatch,high,200,0,no`, sample())).toMatchObject({
      ok: false, errors: ['Line 2: reviewer "Zed" is not on the team', "Line 2: minutes must be a whole number from 1 to 2400"],
    });
  });
});

describe("saved plans", () => {
  it("come back exactly", () => {
    expect(parsePlan(JSON.parse(exportPlan(sample())))).toEqual({ ok: true, plan: sample(), notes: [] });
  });
  it("are refused when a reference or a number is wrong", () => {
    const broken = (f: (p: ReturnType<typeof sample>) => void) => { const p = sample(); f(p); return parsePlan(p).ok; };
    expect(broken((p) => { p.changes[0].author = "ghost"; })).toBe(false);
    expect(broken((p) => { p.people[0].minutes = -5; })).toBe(false);
    expect(broken((p) => { p.bar.high = 0; })).toBe(false);
    expect(broken((p) => { p.promises[0].due = 12; })).toBe(false);
    expect(broken((p) => { p.repairs[0].holder = "ghost"; })).toBe(false);
    expect(broken((p) => { p.people.push({ ...p.people[0] }); })).toBe(false);
    for (const junk of [null, 4, [], {}, { people: 3 }]) expect(parsePlan(junk).ok).toBe(false);
  });
});

it("refuses a saved plan whose review has an area that is not text", () => {
  const p = JSON.parse(exportPlan(sample()));
  p.reviews[0].area = { x: 1 };
  expect(parsePlan(p)).toMatchObject({ ok: false, errors: ["Review r1: a value is wrong"] });
});

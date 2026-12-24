import { describe, expect, it } from "vitest";
import { giveAnswer } from "../src/core/answers";
import { roster } from "./helpers";

const S = (name: string, o: Partial<{ pref: string; div: string; type: string; fte: string; start: string; end: string; work: string; home: string; pay: string }> = {}) =>
  [name, o.pref ?? "", o.div ?? "Art", "Artist", o.type ?? "Permanent", o.fte ?? "1", o.start ?? "01/02/2024", o.end ?? "", o.work ?? "", o.home ?? "", o.pay ?? "90000"].join(",");
const P = (no: string, sur: string, given: string, o: Partial<{ home: string; cc: string; start: string; end: string; pay: string; fte: string }> = {}) =>
  [no, sur, given, o.home ?? "", o.cc ?? "1", "Permanent", o.start ?? "1 Feb 2024", o.end ?? "", o.pay ?? "90000", o.fte ?? "1"].join(",");
const L = (no: string, contact: string, o: Partial<{ cc: string; last: string; email: string }> = {}) =>
  [no, "Trade", contact, o.email ?? "", o.cc ?? "1", "500", "2025-01-01", o.last ?? "2026-03-01", ""].join(",");
const kinds = (r: ReturnType<typeof roster>) => r.questions.map((q) => q.kind).sort();

describe("who is the same person", () => {
  it("joins a short name, capitals and an accent when the start date agrees", () => {
    const r = roster({ sheet: [S("Jon Marsh"), S("Anika Sorensen")], payroll: [P("1", "MARSH", "Jonathan"), P("2", "SØRENSEN", "Anika")] });
    expect(r.people).toHaveLength(2);
    expect(r.questions).toEqual([]);
  });
  it("joins a changed surname on the same email address", () => {
    const r = roster({ sheet: [S("Priya Thomas", { home: "p@m.example" })], payroll: [P("1", "NAIR", "Priya", { home: "p@m.example" })] });
    expect([r.people.length, kinds(r)]).toEqual([1, []]);
  });
  it("does not join two people who share a mailbox", () => {
    const r = roster({ ledger: [L("S1", "Aroha Tane", { email: "crew@x.example" }), L("S2", "Ravi Sund", { email: "crew@x.example" })] });
    expect(r.people).toHaveLength(2);
  });
  it("asks when the name is all that agrees", () => {
    const r = roster({ sheet: [S("Kai Tran")], payroll: [P("1", "TRAN", "Kai")], ledger: [L("S1", "Kai Tran", { cc: "2" })] });
    expect(kinds(r)).toEqual(["SAME"]);
    expect(r.questions[0].divisions).toEqual(["Art", "Sound"]);
    expect([r.low, r.high]).toEqual([1, 2]);
  });
  it("does not ask about two people with one name who each have their own rows in two systems", () => {
    const r = roster({
      sheet: [S("Sam Lee", { home: "a@m.example" }), S("Sam Lee", { div: "Sound", start: "01/05/2025", home: "b@m.example" })],
      payroll: [P("1", "LEE", "Sam", { home: "a@m.example" }), P("2", "LEE", "Sam", { cc: "2", start: "1 May 2025", home: "b@m.example" })],
    });
    expect([r.people.length, kinds(r)]).toEqual([2, []]);
  });
  it("reads two payroll numbers with a gap between them as someone who came back", () => {
    const r = roster({ sheet: [S("Lin Abel", { home: "l@m.example" })], payroll: [P("1", "ABEL", "Lin", { home: "l@m.example", start: "1 Jan 2019", end: "30 Jun 2023", pay: "70000" }), P("2", "ABEL", "Lin", { home: "l@m.example" })] });
    expect([r.people.length, kinds(r), r.people[0].rate]).toEqual([1, [], 90000]);
  });
  it("asks when one person holds two payroll numbers at once", () => {
    const r = roster({ sheet: [S("Lin Abel", { home: "l@m.example" })], payroll: [P("1", "ABEL", "Lin", { home: "l@m.example" }), P("2", "ABEL", "Lin", { home: "l@m.example" })] });
    expect(kinds(r)).toEqual(["SAME"]);
  });
  it("an answer of one person brings up the double payment behind it", () => {
    const rows = { sheet: [S("Kai Tran")], payroll: [P("1", "TRAN", "Kai")], ledger: [L("S1", "Kai Tran", { cc: "2" })] };
    const q = roster(rows).questions[0];
    const same = roster(rows, {}, giveAnswer({}, q, "same"));
    expect([same.people.length, kinds(same)]).toEqual([1, ["TWICE"]]);
    const two = roster(rows, {}, giveAnswer({}, q, "two"));
    expect([two.people.length, kinds(two)]).toEqual([2, []]);
  });
});

describe("pay", () => {
  const pay = (sheet: Parameters<typeof S>[1], payroll: Parameters<typeof P>[3], p = {}) =>
    roster({ sheet: [S("Ann Doe", sheet)], payroll: [P("1", "DOE", "Ann", payroll)] }, p);
  it("part time: 95,000 full time at three days is 57,000 paid", () => {
    const r = pay({ pay: "95000", fte: "3 days" }, { pay: "57000", fte: "0.6" });
    expect([kinds(r), r.people[0].rate, r.people[0].fte]).toEqual([[], 95000, 0.6]);
  });
  it("with super: 100,800 is 90,000 plus 12%", () => {
    const r = pay({ pay: "100800" }, { pay: "90000" });
    expect([kinds(r), r.people[0].rate]).toEqual([[], 90000]);
    expect(r.people[0].settled[0].text).toMatch(/super/);
  });
  it("same rate but different hours is still a pay difference: 90,000 against 72,000", () => {
    const r = pay({ fte: "0.8" }, {});
    expect(kinds(r)).toEqual(["PAY"]);
    expect(r.questions[0].atRisk).toBeCloseTo(18000 / 26);
  });
  it("a small difference goes to the owner, and changing the owner changes the figure", () => {
    expect(pay({ pay: "90300" }, {}).people[0].rate).toBe(90000);
    expect(pay({ pay: "90300" }, {}, { owners: { name: "payroll", division: "sheet", type: "sheet", start: "payroll", pay: "sheet" } }).people[0].rate).toBe(90300);
  });
  it("a difference above the limit is asked, and 1 dollar decides it", () => {
    expect(kinds(pay({ pay: "90500" }, {}))).toEqual([]);
    expect(kinds(pay({ pay: "90501" }, {}))).toEqual(["PAY"]);
  });
  it("takes a figure neither system had", () => {
    const rows = { sheet: [S("Ann Doe", { pay: "96000" })], payroll: [P("1", "DOE", "Ann")] };
    const a = giveAnswer({}, roster(rows).questions[0], "own", "93500");
    expect(roster(rows, {}, a).people[0].rate).toBe(93500);
  });
});

describe("who still works here", () => {
  it("ended in payroll, still on the sheet", () => expect(kinds(roster({ sheet: [S("Ann Doe")], payroll: [P("1", "DOE", "Ann", { end: "20 Feb 2026" })] }))).toEqual(["LEFT"]));
  it("ended on the sheet, still being paid", () => expect(kinds(roster({ sheet: [S("Ann Doe", { end: "13/02/2026" })], payroll: [P("1", "DOE", "Ann")] }))).toEqual(["LEFT"]));
  it("on payroll and still invoicing", () => expect(kinds(roster({ sheet: [S("Ann Doe")], payroll: [P("1", "DOE", "Ann")], ledger: [L("S1", "Ann Doe")] }))).toEqual(["TWICE"]));
  it("a last invoice within two weeks of joining payroll is normal", () =>
    expect(kinds(roster({ sheet: [S("Ann Doe", { start: "20/02/2026" })], payroll: [P("1", "DOE", "Ann", { start: "20 Feb 2026" })], ledger: [L("S1", "Ann Doe")] }))).toEqual([]));
  it("on the sheet, paid by nobody", () => expect(kinds(roster({ sheet: [S("Ann Doe")] }))).toEqual(["NOPAY"]));
  it("starts after the pay day, so nothing to ask and not counted yet", () => {
    const r = roster({ sheet: [S("Ann Doe", { start: "01/04/2026" })] });
    expect([kinds(r), r.high, r.people[0].startsLater]).toEqual([[], 0, true]);
  });
  it("paid, and unknown to HR", () => expect(kinds(roster({ payroll: [P("1", "DOE", "Ann")] }))).toEqual(["GHOST"]));
  it("listed as permanent, paid by invoice", () => expect(kinds(roster({ sheet: [S("Ann Doe")], ledger: [L("S1", "Ann Doe")] }))).toEqual(["TYPE"]));
  it("everyone agrees she left but her login works", () => {
    const r = roster({ sheet: [S("Ann Doe", { end: "13/02/2026" })], payroll: [P("1", "DOE", "Ann", { end: "13 Feb 2026" })], logins: ["adoe,Ann Doe,,Art,User,Enabled,2026-02-20"] });
    expect(kinds(r)).toEqual([]);
    expect(r.loginsToClose[0]).toMatchObject({ login: "adoe", why: expect.stringContaining("after") });
  });
  it("a contractor who left on the sheet and still sends invoices is asked about, not loaded", () => {
    const rows = { sheet: [S("Cy Fox", { type: "Contractor", end: "31/12/2025", pay: "" })], ledger: [L("S1", "Cy Fox")] };
    const r = roster(rows);
    expect([kinds(r), r.low, r.high]).toEqual([["LEFT"], 0, 1]);
    expect(r.questions[0].why).toMatch(/HR sheet says the last day was 31 Dec 2025.*last invoice came on 1 Mar 2026/);
    const left = roster(rows, {}, giveAnswer({}, r.questions[0], "left"));
    expect([left.high, left.people[0].jobs.join()]).toEqual([0, expect.stringMatching(/stop invoices from supplier S1/)]);
    expect(roster(rows, {}, giveAnswer({}, r.questions[0], "here")).people[0]).toMatchObject({ type: "Contractor", state: "in", dayRate: 500 });
  });
  it("someone held out is still asked about when payroll ends them later", () => {
    const rows = (end = "") => ({ sheet: [S("Ann Doe", { pay: "96000" })], payroll: [P("1", "DOE", "Ann", { end })] });
    const holds = { "payroll:1": { id: "payroll:1", who: "Ann Doe", division: "Art", minutes: 20 } };
    expect(kinds(roster(rows(), {}, {}, holds))).toEqual([]);
    expect(kinds(roster(rows("20 Feb 2026"), {}, {}, holds))).toEqual(["LEFT"]);
  });
  it("start dates a year apart are asked, three days apart are not", () => {
    const go = (start: string) => kinds(roster({ sheet: [S("Ann Doe", { start, home: "a@m.example" })], payroll: [P("1", "DOE", "Ann", { home: "a@m.example" })] }));
    expect([go("04/02/2024"), go("01/02/2025")]).toEqual([[], ["START"]]);
  });
});

describe("an answer is only good for the evidence it was given on", () => {
  const rows = (payroll: string, start = "1 Feb 2024") => ({ sheet: [S("Ann Doe", { pay: "88000" })], payroll: [P("1", "DOE", "Ann", { pay: payroll, start })] });
  const answers = giveAnswer({}, roster(rows("82000")).questions[0], "payroll");
  it("holds when something else changes", () => expect(kinds(roster(rows("82000", "2 Feb 2024"), {}, answers))).toEqual([]));
  it("opens again, and says what changed", () => {
    const q = roster(rows("85000"), {}, answers).questions[0];
    expect(q.reopened!.changes.join()).toMatch(/82,000.*85,000/);
    const again = giveAnswer(answers, q, "sheet");
    expect(roster(rows("85000"), {}, again).people[0].rate).toBe(88000);
    expect(again[q.key].spent).toBe(60);
  });
  it("is set aside when the systems now agree", () => {
    const r = roster(rows("88000"), {}, answers);
    expect([kinds(r), r.unused]).toEqual([[], [Object.keys(answers)[0]]]);
  });
});

it("each system's count walks to the roster: says, less counted wrongly, plus missing", () => {
  const r = roster({
    sheet: [S("Ann Doe"), S("Bo Ray"), S("Cy Fox", { type: "Contractor" }), S("Di Orr", { end: "01/02/2026" })],
    payroll: [P("1", "DOE", "Ann")], ledger: [L("S1", "Cy Fox")],
    logins: ["ad,Ann Doe,,Art,User,Enabled,", "do,Di Orr,,Art,User,Enabled,", "farm,Render Farm,,,Shared,Enabled,"],
  });
  expect([r.low, r.high]).toEqual([2, 3]);
  const by = Object.fromEntries(r.systems.map((s) => [s.src, [s.says, s.extra, s.byDesign, s.missing]]));
  expect(by).toEqual({ sheet: [3, 0, 0, 0], payroll: [1, 0, 1, 1], ledger: [1, 0, 2, 0], logins: [2, 1, 0, 2] });
  for (const s of r.systems) expect(s.says - s.extra + s.byDesign + s.missing).toBe(3);
});

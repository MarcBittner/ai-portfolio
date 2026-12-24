import { describe, expect, it } from "vitest";
import { advise, ASSUME, evaluate, people, type Context, type Control } from "./plan";
import { rehearse } from "./rehearse";
import { record } from "./record";
import { SAMPLE, SAMPLE_NEWER } from "./sample";
import { CONTROL, why } from "../words";
import { q, script } from "./script";
import { parseTenant } from "./tenant";

const t = parseTenant(SAMPLE).tenant!, newer = parseTenant(SAMPLE_NEWER).tenant!;
const ctx = (over: Partial<Context> = {}): Context => ({ wave: "Analysis Divisions", days: 14, lookback: 90, assume: ASSUME, answers: {}, ...over });
const EST = "Bill cost estimates";

describe("the sample office", () => {
  it("counts people by hand: 6 tax less 1, 6 health less 2", () => {
    expect(people(evaluate(t, EST, [], ctx()).copilotLeaks)).toHaveLength(9);
    expect(people(evaluate(t, "Contract evaluations", [], ctx()).copilotLeaks)).toHaveLength(22);
    expect(people(evaluate(t, "OneDrive of a departed analyst", [], ctx()).copilotLeaks)).toHaveLength(16);
  });

  it("the obvious fix on the estimates site leaves nine wrong readers and locks out three of the team", () => {
    const e = evaluate(t, EST, ["root"], ctx());
    expect(people(e.copilotLeaks)).toHaveLength(9);
    expect(people(e.cutOff)).toEqual(["Aisha Rahman", "Bea Castell", "Colin Webb"]);
  });

  it("names a file that all the counted people reach, not one that two of them reach", () => {
    const one = (c: Control) => evaluate(t, EST, [c], ctx());
    const text = why(advise(t, EST, ctx()).final, { root: one("root"), restrict: one("restrict"), hide: one("hide"), label: one("label") });
    expect(text[0]).toContain("answer 9 people from /Estimates/Committee requests/");
    expect(CONTROL.hide.effect).not.toContain("Everyone can");
    const fresh = parseTenant(SAMPLE_NEWER.replace("Dmitri Volkov;Mina Park", "Dmitri Volkov;Mina Park;Uma Devi")).tenant!;
    const failure = rehearse(t, fresh, { [EST]: ["root"] }, ctx()).sites[0].failure;
    expect(failure).toMatch(/Volkov, .* and 6 more from \/Estimates\/Revised scores/);
  });

  it("gives each site its own answer", () => {
    const got = Object.fromEntries(t.sites.map((s) => [s.name, advise(t, s.name, ctx()).final.controls]));
    expect(got).toEqual({
      [EST]: ["grant", "root", "folders"], "Contract evaluations": ["folders"], "Personnel actions": ["restrict"],
      "OneDrive of a departed analyst": ["restrict"], "Staff hub": ["label"], "Methods and training": [],
    });
  });

  it("three days before the licenses, one site cannot be made ready", () => {
    const got = Object.fromEntries(t.sites.map((s) => { const a = advise(t, s.name, ctx({ days: 3 })); return [s.name, [a.stopgap?.controls ?? null, a.earliest]]; }));
    expect(got).toEqual({
      [EST]: [["hide"], 1], "Contract evaluations": [null, 5], "Personnel actions": [["hide"], 1],
      "OneDrive of a departed analyst": [["label"], 2], "Staff hub": [null, 1], "Methods and training": [null, 0],
    });
  });

  it("asks about Rosa, and about Mina only when it looks back further", () => {
    expect(evaluate(t, EST, [], ctx()).questions.map((x) => x.person)).toEqual(["Rosa Lind"]);
    expect(evaluate(t, EST, [], ctx({ lookback: 180 })).questions.map((x) => x.person).sort()).toEqual(["Mina Park", "Rosa Lind"]);
  });

  it("the plan passes on its own export, fails on the newer one, and passes once planned again", () => {
    const plan = (x: typeof t) => Object.fromEntries(x.sites.map((s) => [s.name, advise(x, s.name, ctx()).final.controls])) as Record<string, Control[]>;
    expect(rehearse(t, t, plan(t), ctx()).sites.map((s) => s.result)).toEqual(Array(5).fill("passed"));
    const bad = rehearse(t, newer, plan(t), ctx()).sites;
    expect(bad.filter((s) => s.result !== "passed").map((s) => s.site)).toEqual([EST]);
    expect(bad[0].failure).toContain("Revised scores");
    expect(rehearse(newer, newer, plan(newer), ctx()).sites.every((s) => s.result === "passed")).toBe(true);
  });
});

describe("the change script", () => {
  const actions = t.sites.flatMap((s) => advise(t, s.name, ctx()).final.actions);
  it("holds one step and one undo for every action, links last on their site", () => {
    const s = script(t, actions);
    expect(s.match(/ Do {3}=/g)).toHaveLength(actions.length);
    expect(s.match(/ Undo =/g)).toHaveLength(actions.length);
    expect(s).toContain("Remove-PnPGroupMember -Group 'Estimates Visitors' -LoginName $AllStaffLogin");
    expect(s).toContain("Set-PnPFolderPermission -List 'Estimates' -Identity '/sites/estimates/Estimates/Committee requests' -User (Get-GroupLogin 'All Staff') -RemoveRole 'Read'");
    expect(s).toContain("Remove-PnPFileSharingLink -FileUrl '/sites/estimates/Estimates/Highway bill score v3.xlsx' -Identity 'lnk-4471' -Force");
  });
  it("cannot be broken out of by a name, curly quotes included", () => {
    expect(q("O'Hara\u2019; Remove-Item *")).toBe("'O''Hara\u2019\u2019; Remove-Item *'");
  });
  it("the change record names the owner's open decision and the rehearsal", () => {
    const e = advise(t, EST, ctx());
    const text = record(t, [{ site: EST, e: e.final, stopgapFor: null }], { [EST]: e.today }, ctx(), null);
    expect(text).toContain("Rosa Lind used /Estimates/Farm bill score v7.xlsx and is not on the team. Decision: open, treated as cut.");
    expect(text).toContain("A deleted sharing link cannot be restored");
    expect(text).toContain("Rehearsal: not run on this plan");
  });
});

import { describe, expect, it } from "vitest";
import { changes, clientNote, decide, headline, laneReason, slowerApproval, teamBrief } from "./advice";
import { optimise } from "./engine";
import { sample } from "./sample";
import type { Portfolio } from "./types";

const MONDAY = "2027-01-04";
const run = (edit: (p: Portfolio) => void = () => {}) => {
  const p = sample(MONDAY);
  edit(p);
  return { p, plan: optimise(p) };
};
const by = (p: Portfolio, name: string) => p.campaigns.find((c) => c.name.startsWith(name))!;
const text = (name: string, r = run()) => decide(by(r.p, name), r.plan.choices[by(r.p, name).id], r.p);

describe("the Monday sample", () => {
  it("leads with the misses, including those reported green", () => {
    const { p, plan } = run();
    expect(headline(p, plan)).toEqual({ total: 8, missing: 5, reportedGreen: 2, rescued: 3, tooLate: 1, waitCost: 155622 });
  });
  it("gives each kind of campaign its own decision and reason", () => {
    expect(text("The Salt")).toMatchObject({ kind: "act", lastDay: "2027-01-06", text: "Move $40,900 from Instagram paid to TikTok creators." });
    expect(text("Night")).toMatchObject({ kind: "late", lastDay: null });
    expect(text("Low Orbit").kind).toBe("wait");
    expect(text("The Under")).toMatchObject({ kind: "stop", text: "Stop X community posts. Frees 16 h, and it still lands at 114%." });
    expect(text("Cold").kind).toBe("fine");
  });
  it("lends the freed hours to the two teams that are short", () => {
    const { p, plan } = run();
    const brief = teamBrief(p, plan);
    expect(brief).toContain("- The Understudies: Stop X community posts. Frees 16 h");
    expect(brief).toContain("- Lend 22 h to other teams.");
    expect(brief.match(/Borrow (12|14) h/g)).toHaveLength(2);
  });
});

describe("after approval, the client turns out to be slower", () => {
  const before = run();
  const approved = { portfolio: before.p, choices: before.plan.choices };
  const after = run((p) => { by(p, "The Salt").approvalDays += 3; });
  const log = changes(approved, after.p, after.plan);

  it("says what the approved plan is still worth and what the new one recovers", () => {
    // The creator rescue ($96,671) is gone; the other two still stand.
    expect(Math.round(log.approvedThen)).toBe(202722);
    expect(Math.round(log.approvedNow)).toBe(106051);
    expect(Math.round(log.replanned)).toBe(159295);
  });
  it("names the closed lane and the campaign that takes over its hours", () => {
    const salt = log.rows.find((r) => r.name === "The Salt Clock")!;
    expect(salt.because).toContain("TikTok creators would go live Tue, Jan 26, 3 days before the date");
    expect(log.rows.find((r) => r.name.startsWith("Low Orbit"))!.because).toContain("hours");
    expect(log.rows.map((r) => r.name)).toHaveLength(2);
  });
  it("has nothing to say when nothing changed", () => {
    expect(changes(approved, before.p, before.plan).rows).toEqual([]);
  });
  it("copes with a campaign that is no longer there", () => {
    const gone = run((p) => { p.campaigns.shift(); });
    expect(changes(approved, gone.p, gone.plan).rows.find((r) => r.name === "The Salt Clock")!.now).toBe("No longer on the sheet.");
  });
  it("does not blame the dates for a choice the reader made", () => {
    const pins = { c7: "hold" };
    const plan = optimise(before.p, pins);
    expect(changes(approved, before.p, plan, pins).rows.find((r) => r.id === "c7")!.because).toBe("You chose this yourself.");
  });
  it("prices each extra approval day", () => {
    expect(slowerApproval(by(before.p, "The Salt"), before.p.rules, MONDAY).map((r) => Math.round(r.after))).toEqual([87, 85, 79, 72]);
  });
});

describe("the note to the client", () => {
  const { p, plan } = run();
  const note = (name: string) => clientNote(by(p, name), plan.choices[by(p, name).id], p);
  it("asks for one decision by a date and says when it is too late", () => {
    const n = note("The Salt");
    expect(n).toContain("Views are up 41% week on week, but");
    expect(n).toContain("by Thu, Jan 7");
    expect(n).toContain("After Mon, Jan 11");
    expect(n).toContain("still short of the target");
  });
  it("is honest when nothing can be changed, and asks for nothing when on target", () => {
    expect(note("Night")).toContain("too late");
    expect(note("Cold")).toContain("nothing from you");
  });
});

describe("a rescue that did not get the hours", () => {
  const r = run((p) => { p.teams.forEach((t) => { t.freeHours = 0; }); p.campaigns = p.campaigns.filter((c) => c.name === "The Salt Clock"); });
  const c = r.p.campaigns[0];
  const note = clientNote(c, r.plan.choices[c.id], r.p);
  it("does not promise the client an answer after the last useful day", () => {
    expect(decide(c, r.plan.choices[c.id], r.p)).toMatchObject({ kind: "hours", lastDay: "2027-01-06" });
    expect(note).not.toContain("next week");
    expect(note).toContain("by Wed, Jan 6");
  });
  it("does not promise a recommendation when the fix is not worth its hours", () => {
    const small = run((p) => { by(p, "The Salt").annualFee = 5000; });
    const salt = by(small.p, "The Salt");
    expect(decide(salt, small.plan.choices[salt.id], small.p).kind).toBe("worth");
    expect(clientNote(salt, small.plan.choices[salt.id], small.p)).not.toContain("bring a recommendation");
  });
});

it("says so when the date has passed, on target or not", () => {
  for (const [toDate, reached] of [[41000, "27%"], [160000, "107%"]] as const) {
    const { p, plan } = run((x) => { Object.assign(by(x, "The Salt"), { release: "2027-01-01", toDate }); });
    const c = by(p, "The Salt");
    expect(decide(c, plan.choices[c.id], p)).toMatchObject({ kind: "over", text: `The date has passed. It reached ${reached} of its goal.` });
    const note = clientNote(c, plan.choices[c.id], p);
    expect(note).toContain(`reached ${toDate.toLocaleString("en-US")} of 150,000 (${reached})`);
    expect(note).not.toMatch(/pace|too late/);
  }
});

it("explains every lane of every campaign", () => {
  const { p, plan } = run();
  for (const c of p.campaigns) for (const l of c.lanes) expect(laneReason(c, l.id, p, plan.choices[c.id]).text).toMatch(/\.$/);
  const orbit = by(p, "Low Orbit");
  expect(laneReason(orbit, "l2", p, plan.choices[orbit.id]).text).toContain("28 h");
});

import { describe, expect, it } from "vitest";
import { lead, person, plan, work, writer } from "./fixtures";
import { simulate } from "./simulate";
import { causes, sayRelease, sayStatus, sayStuck } from "./words";
import type { Plan } from "./types";

const why = (p: Plan, id = "A") => causes(p, simulate(p), p.work.find((w) => w.id === id)!).map((c) => `${c.count} ${c.text}`);

describe("work that waits for other work", () => {
  it("does not merge before it, even when its own code is already written", () => {
    // A is written Mon to Wed, approved Thu 14 and merges that day. B may only be approved from Fri 15 on.
    const p = plan([writer(), person("other"), lead()], [work("A", { days: 3 }), work("B", { owner: "other", days: 0, after: "A" })]);
    const run = simulate(p);
    expect(run.fates.get("A")!.merged).toBe(3);
    expect(run.fates.get("B")!.steps).toEqual(["wait-work", "wait-work", "wait-work", "wait-work", "review"]);
    expect(run.fates.get("B")!.merged).toBe(4);
  });
  it("holds with no approval left either", () => {
    const p = plan([writer(), person("other"), lead()], [work("A"), work("B", { owner: "other", days: 0, review: 0, after: "A" })]);
    expect([simulate(p).fates.get("A")!.merged, simulate(p).fates.get("B")!.merged]).toEqual([1, 2]);
  });
});

describe("the reason on the screen", () => {
  it("names the coaching, not a free person, while the mentor is on call", () => {
    const p = { ...plan([lead({ onCall: ["2027-01-18"] }), person("senior")], [work("A", { owner: "lead", days: 4 })]),
      coaching: [{ person: "senior", mentor: "lead", area: "pki" }] };
    // Coaching Mon and Tue, writing Wed to Fri, on call for a week, last day of writing Mon 25, approval Tue 26.
    expect(why(p)[0]).toBe("5 the owner, lead, is on call");
    const q = { ...plan([lead({ onCall: ["2027-01-11"] }), person("senior")], [work("A", { owner: "lead", days: 0 })]),
      coaching: [{ person: "senior", mentor: "lead", area: "pki" }] };
    expect(why(q)).toEqual(["7 senior may not approve pki before lead has finished coaching"]);
  });
  it("does not say the author may approve when nobody may", () => {
    const p = plan([writer()], [work("A")]);
    expect(why(p)[0]).toContain("nobody may approve pki");
    expect(sayStuck(p, p.work[0])).toBe("nobody may approve pki");
    const q = plan([lead()], [work("A", { owner: "lead" })]);
    expect(sayStuck(q, q.work[0])).toBe("nobody except the author, lead, may approve pki");
  });
  it("tells days before the promise apart from days left to merge", () => {
    // Merges Tue 12, could merge until Thu 21, leaves 28 Jan, one day before the promise.
    const p = plan([writer(), lead()], [work("A", { delivery: "self-hosted", due: "2027-01-29" })]);
    const run = simulate(p);
    expect(sayStatus(run, p.work[0])).toBe("28 Jan, merge has 7 days to spare");
    expect(sayRelease(p, run, p.work[0])).toContain("28 Jan release, after at least 5 days in the cloud");
  });
});

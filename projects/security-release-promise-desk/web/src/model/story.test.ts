import { describe, expect, it } from "vitest";
import { advise, neededFor, tryFor, type Allowed } from "./advise";
import { applyAll, onCallGaps } from "./changes";
import { readPlan } from "./intake";
import { SAMPLE } from "./sample";
import { restore } from "./saved";
import { simulate } from "./simulate";
import type { Plan } from "./types";
import { bottleneck, causes, headline, held, note, sayRelease, sayStatus, stuck, thaw } from "./words";

const all: Allowed = { lend: true, swap: true, stop: true, coach: true };
const read = readPlan(SAMPLE);
if ("errors" in read) throw new Error(read.errors.join());
const base = read.plan;
const say = (p: Plan) => headline(p, simulate(p)).text;
const status = (p: Plan, id: string) => sayStatus(simulate(p), p.work.find((w) => w.id === id)!);
const outage = { type: "outage", service: "secret reads", date: "2027-01-11", minutes: 6 } as const;

// The path the README walks, so the words there stay true.
describe("the sample, step by step", () => {
  const best = advise(base, all).options[0];
  const fixed = applyAll(base, best.changes);

  it("starts with three late promises behind one person", () => {
    const run = simulate(base);
    expect(say(base)).toBe("3 of 7 promises will be late, and 1 of those dates cannot move.");
    expect(bottleneck(base, run)).toMatchObject({ person: "Certs lead", ids: ["PKI-18", "PKI-22", "SGN-09"], soleFor: ["pki", "signing", "enrolment"] });
    expect(status(base, "PKI-18")).toBe("9 Mar, 18 days late");
    const w = base.work.find((x) => x.id === "PKI-18")!;
    expect(causes(base, run, w)).toEqual([
      { text: "Certs lead, the only other person who may approve pki, is on call", count: 4, person: "Certs lead" }]);
    expect(sayRelease(base, run, w)).toBe("Merges on 26 Jan and leaves with the 25 Feb release, after at least 5 days in the cloud. "
      + "The customer needs 8 days to import it, so it is in use on 9 Mar. To arrive in time it had to merge by 21 Jan.");
    expect(stuck(base).map((x) => x.id)).toEqual(["PKI-25", "SGN-11"]);
    expect(onCallGaps(base)).toEqual([]);
  });

  it("shows that first place and more people do not help the bank", () => {
    const tries = tryFor(base, "PKI-18", all);
    expect(tries.filter((t) => t.change.type === "first" || t.change.type === "owner").every((t) => !t.helps)).toBe(true);
    expect(tries.filter((t) => t.helps).map((t) => t.change.type)).toEqual(["swap", "coach", "coach"]);
  });

  it("finds who has to be coached so that stuck work can merge", () => {
    const tries = tryFor(base, "PKI-25", all);
    expect(tries.filter((t) => t.helps).map((t) => t.change.type)).toContain("coach");
    expect(tries.find((t) => t.change.type === "first")?.helps).toBe(false);
  });

  it("keeps all seven with two changes, each of them needed", () => {
    expect(best.changes.map((c) => c.type)).toEqual(["swap", "coach"]);
    expect(say(fixed)).toBe("All 7 promises will be kept.");
    expect(neededFor(base, best.changes).every((n) => n.missed.length > 0)).toBe(true);
  });

  it("breaks again after an outage, finds no way round it, and recovers with a new date", () => {
    const hit = applyAll(fixed, [outage]);
    expect(say(hit)).toBe("1 of 7 promises will be late.");
    expect(status(hit, "SEC-37")).toBe("8 Feb, 11 days late");
    expect(thaw(hit, "secret reads")).toBe("2027-02-08");
    expect(held(hit, simulate(hit))).toEqual([{ service: "secret reads", ids: ["SEC-37"], until: "2027-02-08" }]);
    expect(bottleneck(hit, simulate(hit))).toBeNull();
    expect(advise(hit, all).options).toEqual([]);
    expect(say(applyAll(hit, [{ type: "redate", id: "SEC-37", due: "2027-02-08" }]))).toBe("All 7 promises will be kept.");
  });

  it("writes a note that says whom to call and what to offer", () => {
    const changes = [...best.changes, outage];
    const p = applyAll(base, changes);
    const text = note(p, simulate(p), changes, base);
    expect(text).toContain("- Payments company about SEC-37. Offer 8 Feb.");
    expect(text).toContain("secret reads: only security and reliability work may merge until 8 Feb.");
    expect(text).toContain("HAPPENED\n- Outage: secret reads down for 6 min on 11 Jan");
    expect(text).toContain("PKI-25 cannot merge: nobody except the author, Certs lead, may approve pki.");
  });
});

describe("what the browser kept", () => {
  const good = { texts: SAMPLE, changes: [outage], allowed: all, floor: 25 };
  it("comes back as it was", () => expect(restore(JSON.stringify(good))).toEqual(good));
  it("is thrown away when it is broken", () => {
    for (const bad of [null, "", "{", "[]", JSON.stringify({ ...good, floor: "x" }), JSON.stringify({ ...good, changes: [{ type: "boom" }] }),
      JSON.stringify({ ...good, texts: { ...SAMPLE, work: "nonsense" } })]) expect(restore(bad)).toBeNull();
  });
});

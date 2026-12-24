import { describe, expect, it } from "vitest";
import { checklistFinishes, closesAt } from "./model";
import { makePlan, newRun } from "./planner";
import { SAMPLES } from "./sample";
import type { Run, Way } from "./types";

const navigator = SAMPLES[0].ways;
const analyst = SAMPLES[1].ways;
const DAY = 1440;
const byId = (ways: Way[], id: string) => ways.find((w) => w.id === id)!;
const order = (p: ReturnType<typeof makePlan>) => p.steps.map((s) => `${s.type === "handover" ? "h:" : ""}${s.wayId}@${s.finish}`);
const freshRun = (r: Partial<Run> = {}): Run => ({ ...newRun(), ...r });

describe("when a way in really closes", () => {
  const f = checklistFinishes(navigator);
  const at = (id: string) => closesAt(byId(navigator, id), navigator, f);

  it("runs today's checklist in list order", () => expect(f).toEqual({ entra: 3, slack: 5, laptop: 8 }));
  it("keeps an app open for its whole session after sign-in is blocked", () => {
    expect(at("m365")).toBe(18);
    expect(at("google")).toBe(3 + 14 * DAY);
  });
  it("takes automatic removal when that comes before the session ends", () => expect(at("care")).toBe(43));
  it("never closes what single sign-on does not cover", () => {
    for (const id of ["phone", "rides", "eligibility", "reminders", "forward"]) expect(at(id)).toBe(Infinity);
  });
  it("does not call a laptop wiped until it has been online", () => {
    const laptop = { ...byId(navigator, "laptop"), onlineIn: 600 };
    expect(closesAt(laptop, [laptop], { laptop: 8 })).toBe(600);
    expect(closesAt({ ...laptop, onlineIn: null }, [laptop], { laptop: 8 })).toBe(Infinity);
    expect(closesAt(laptop, [laptop], {})).toBe(Infinity);
  });
  it("ends a key with its account only when the account is removed, not when a session runs out", () => {
    const key: Way = { ...byId(navigator, "reminders"), id: "k", closesWith: "google" };
    const ways = [...navigator, key];
    expect(closesAt(key, ways, { entra: 3 })).toBe(Infinity);
    expect(closesAt(key, ways, { entra: 3, google: 9 })).toBe(9);
    expect(closesAt({ ...key, closesWith: "care" }, ways, { entra: 3 })).toBe(43);
  });
  it("ignores automatic closing once the log has shown the way open", () => {
    expect(closesAt(byId(navigator, "care"), navigator, { entra: 3 }, ["care"])).toBe(Infinity);
    expect(closesAt(byId(navigator, "care"), navigator, { entra: 3, care: 900 }, ["care"])).toBe(900);
  });
});

describe("the plan", () => {
  it("cuts most members per minute first and leaves alone what closes itself in time", () => {
    const p = makePlan(navigator, 60, 2 * DAY);
    expect(order(p)).toEqual(["entra@3", "eligibility@13", "reminders@17", "google@21", "forward@23", "phone@28",
      "laptop@31", "rides@43"]);
    expect(p.lastClose).toBe(43);
    expect(p.overrun).toBe(0);
    expect(p.losses).toEqual([]);
    expect(p.recordHours).toBeCloseTo(3591.25);
  });
  it("puts handovers before the last hour when there is notice", () => {
    const p = makePlan(navigator, 60, 2 * DAY);
    expect(p.prep.map((s) => [s.wayId, s.start, s.finish]).sort()).toEqual([["care", -20, 0], ["phone", -25, -15], ["reminders", -15, 0]]);
  });
  it("without notice, defers the handover that costs least and says what breaks", () => {
    const p = makePlan(navigator, 60, 0);
    expect(order(p)).toEqual(["entra@3", "eligibility@13", "reminders@17", "google@21", "forward@23", "laptop@26",
      "rides@38", "phone@53", "h:reminders@68"]);
    expect(p.steps.find((s) => s.wayId === "phone")!.handoverFirst).toBe(true);
    expect(p.losses.map((l) => [l.wayId, l.from, l.to])).toEqual([["care", null, null], ["reminders", 17, 68]]);
  });
  it("keeps both handovers first when the limit allows it", () => {
    const p = makePlan(navigator, 240, 0);
    expect(p.losses.map((l) => l.wayId)).toEqual(["care"]);
  });
  it("takes a step by hand when the limit is shorter than the automatic removal", () => {
    const p = makePlan(navigator, 30, 2 * DAY);
    expect(p.finishes.care).toBeDefined();
    expect(p.lastClose).toBe(49);
    expect(p.overrun).toBe(19);
    expect(p.helper!.sort()).toEqual(["eligibility", "rides"]);
  });
  it("names what nobody can close inside the limit", () => {
    expect(makePlan(navigator, 15, 2 * DAY).floors).toEqual(["m365"]);
    expect(makePlan(navigator, 60, 2 * DAY).floors).toEqual([]);
  });
  it("never promises a laptop that has not been seen", () => {
    const p = makePlan(analyst, 60, 0);
    expect(p.unknown).toEqual(["laptop"]);
    expect(p.finishes.laptop).toBeDefined();
    expect(p.lastClose).toBeLessThanOrEqual(60);
  });
  it("closes the parent account when a key depends on an app that would only time out", () => {
    const key: Way = { ...byId(navigator, "reminders"), id: "k", name: "k", closesWith: "google", handover: null };
    const google = { ...byId(navigator, "google"), sessionMinutes: 10 };
    const p = makePlan([byId(navigator, "entra"), google, key], 60, 0);
    expect(order(p)).toEqual(["entra@3", "google@7"]);
    expect(p.lastClose).toBe(7);
  });
});

describe("failure and recovery", () => {
  it("does the other steps while a failed one waits, and says the new end", () => {
    const run = freshRun({ now: 13, done: { entra: 3 }, retryAt: { eligibility: 43 }, handed: ["care", "phone", "reminders"] });
    const p = makePlan(navigator, 60, 0, run);
    expect(order(p)).toEqual(["reminders@17", "google@21", "forward@23", "phone@28", "laptop@31", "rides@43", "eligibility@53"]);
    expect(p.lastClose).toBe(53);
    expect(p.overrun).toBe(0);
    expect(p.losses).toEqual([]);
  });
  it("waits for the retry time when nothing else is left", () => {
    const done = { entra: 3, reminders: 17, google: 21, forward: 23, phone: 28, laptop: 31, rides: 43 };
    const run = freshRun({ now: 43, done, retryAt: { eligibility: 70 }, handed: ["care", "phone", "reminders"] });
    const p = makePlan(navigator, 60, 0, run);
    expect(p.steps[0]).toMatchObject({ wayId: "eligibility", start: 70, finish: 80 });
    expect(p.overrun).toBe(20);
  });
  it("moves on from a failed account block and cuts by hand what now closes too late by itself", () => {
    const run = freshRun({ now: 3, retryAt: { entra: 33 }, handed: ["care", "phone", "reminders"] });
    const p = makePlan(navigator, 60, 0, run);
    expect(p.steps[0].wayId).toBe("eligibility");
    expect(p.finishes.care).toBeDefined();
  });
  it("plans a way again when the log showed it open", () => {
    const done = { entra: 3, eligibility: 13, google: 21, forward: 23, phone: 28, laptop: 31, rides: 43 };
    const run = freshRun({ now: 900, done, forced: ["reminders"], handed: ["care", "phone", "reminders"] });
    const p = makePlan(navigator, 60, 0, run);
    expect(order(p)).toEqual(["reminders@904"]);
    expect(p.overrun).toBe(844);
  });
});

function permutations<T>(a: T[]): T[][] {
  return a.length < 2 ? [a] : a.flatMap((x, i) => permutations([...a.slice(0, i), ...a.slice(i + 1)]).map((r) => [x, ...r]));
}

it("matches the best of every possible order, on 60 random lists", () => {
  let seed = 7;
  const rnd = (n: number) => (seed = (seed * 48271) % 2147483647) % n;
  for (let i = 0; i < 60; i++) {
    const cuts = Array.from({ length: 6 }, (_, k): Way => ({ ...byId(navigator, "forward"), id: `w${k}`,
      records: 1 + rnd(3000), handsOn: 1 + rnd(20) }));
    const ways = [byId(navigator, "entra"), ...cuts];
    const cost = (list: Way[]) => list.reduce((s, w) => ((s.t += w.handsOn!), (s.c += s.t * w.records), s), { t: 3, c: 0 }).c / 60;
    expect(makePlan(ways, 1000, 0).recordHours).toBeCloseTo(Math.min(...permutations(cuts).map(cost)));
  }
});

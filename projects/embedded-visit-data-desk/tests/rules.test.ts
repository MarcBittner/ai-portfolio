import { describe, expect, it } from "vitest";
import { judge, launch, recommend, safePlan, snapshot, tally, type Ask, type Patient } from "@/lib/rules";
import { samplePatients, sampleAsks } from "@/lib/sample";

const now = new Date("2026-03-10T12:00:00Z");
const patients = samplePatients("sleep", now);
const asked = sampleAsks("sleep");
const who = (name: string) => patients.find((p) => p.name.startsWith(name)) as Patient;
const ask = (field: Ask["field"], use: Ask["use"], road: Ask["road"]): Ask => ({ field, use, road, quote: "" });
const verdicts = (a: Ask) => patients.map((p) => `${p.name.split(" ")[0]}:${judge(a, p, now).verdict}`).join(" ");

describe("the sample request as the client asked it", () => {
  // Worked out by hand: diagnosis 6, medication 4, next visit 3, medication again 4, goal 5, notes ready 3, score 8.
  it("would send 33 of 52 values that must not go out", () => {
    const t = tally(asked, patients, now);
    expect(asked.map((a) => patients.filter((p) => judge(a, p, now).verdict === "leak").length)).toEqual([6, 4, 3, 4, 5, 3, 8]);
    expect(t).toMatchObject({ leaks: 33, values: 52, people: 8 });
  });
  it("judges the diagnosis patient by patient", () => {
    expect(verdicts(ask("diagnosis", "show", "post"))).toBe("Ana:excess Ben:leak Chloe:leak Dev:leak Elif:leak Frank:leak Grace:excess Hugo:leak");
  });
});

describe("the safe plan", () => {
  const plan = safePlan(asked);
  it("sends nothing it may not and still does each job where it can", () => {
    expect(tally(plan, patients, now).leaks).toBe(0);
    expect(plan.map((a) => a.road)).toEqual(["card", "card", "card", "instruction", "send", "nudge", "hold"]);
    expect(tally(plan, patients, now).served).toEqual([[7, 8], [5, 6], [8, 8], [3, 8], [3, 8], [4, 8], [0, 8]]);
  });
  it("hands over the instruction, never the medication behind it", () => {
    expect(snapshot(plan, who("Ana"), now)).toEqual({ "program.action": "pause", "tracker.goal": "In bed 23:30, up 06:30", nudge: true });
  });
  it("holds an instruction back when the client could read a refused medication out of it", () => {
    const pete = samplePatients("alcohol", now).find((p) => p.name === "Pete J.")!;
    const wish = ask("medication", "decide", "instruction");
    expect(judge(wish, pete, now)).toMatchObject({ verdict: "held", why: expect.stringMatching(/Medications/) });
    expect(judge(wish, { ...pete, categories: [...pete.categories, "medications"] }, now).verdict).toBe("sent");
  });
  it("sends only the nudge for a patient who allowed visits alone, and nothing without a permission", () => {
    expect(snapshot(plan, who("Ben"), now)).toEqual({ nudge: true });
    expect(snapshot(plan, who("Dev"), now)).toEqual({});
  });
});

describe("why something is held", () => {
  const why = (p: Patient, a = ask("tracker.goal", "decide", "send")) => judge(a, p, now).why;
  it("names the reason", () => {
    expect(why(who("Dev"))).toMatch(/never signed/);
    expect(why(who("Elif"))).toMatch(/ran out/);
    expect(why(who("Frank"))).toMatch(/substance use/i);
    expect(why(who("Ben"))).toMatch(/care plan/i);
    expect(why(who("Chloe"))).toMatch(/not signed the visit/);
    expect(why({ ...who("Ana"), withdrawnAt: now.toISOString() })).toMatch(/withdrew/);
  });
  it("needs the separate consent for the whole substance use visit, even its date", () => {
    expect(judge(ask("next_visit", "decide", "send"), who("Frank"), now).verdict).toBe("held");
    const f = { ...who("Frank"), categories: [...who("Frank").categories, "substance" as const] };
    expect(judge(ask("next_visit", "decide", "send"), f, now).verdict).toBe("sent");
  });
  it("treats the last second of a permission as valid and the next one as not", () => {
    const p = { ...who("Ana"), expiresAt: now.toISOString() };
    const a = ask("tracker.goal", "decide", "send");
    expect(judge(a, p, now).verdict).toBe("sent");
    expect(judge(a, p, new Date(now.getTime() + 1)).verdict).toBe("held");
  });
  it("lets no permission cover free text or offers", () => {
    expect(judge(ask("note", "decide", "send"), who("Ana"), now).verdict).toBe("held");
    expect(judge(ask("note", "decide", "post"), who("Ana"), now).verdict).toBe("leak");
    expect(judge(ask("score", "market", "send"), who("Ana"), now).verdict).toBe("held");
  });
  it("says when a road cannot do the job", () => {
    const j = judge(ask("medication", "decide", "card"), who("Ana"), now);
    expect(j.verdict).toBe("held");
    expect(j.why).toMatch(/cannot/);
  });
  it("shows the patient their own record without any permission, once signed", () => {
    expect(judge(ask("diagnosis", "show", "card"), who("Dev"), now).verdict).toBe("shown");
    expect(judge(ask("diagnosis", "show", "card"), who("Chloe"), now).verdict).toBe("held");
  });
});

it("asks the client when no purpose was given", () => {
  expect(recommend("diagnosis", "unknown")).toBe("hold");
  expect(judge(ask("diagnosis", "unknown", "post"), who("Ana"), now).verdict).toBe("leak");
});

describe("may it be switched on", () => {
  const plan = safePlan(asked);
  it("needs checked wishes and a client server that refuses a late message", () => {
    expect(launch(asked, patients, now, "number")).toBe("unchecked");
    expect(launch(plan, patients, now, "repeat")).toBe("late_message");
    expect(launch(plan, patients, now, "number")).toBe("ready");
    expect(launch([], patients, now, "number")).toBe("empty");
  });
  it("does not call it safe while a client still holds what a patient took back", () => {
    expect(launch(plan, patients, now, "number", 1)).toBe("correction");
    expect(launch(plan, patients, now, "repeat", 1)).toBe("late_message");
  });
  it("stays closed while a wish is posted unchecked, even if nobody is hurt today", () => {
    const only = [ask("tracker.goal", "decide", "post")];
    expect(tally(only, [who("Ana")], now).leaks).toBe(0);
    expect(launch(only, [who("Ana")], now, "number")).toBe("unchecked");
  });
});

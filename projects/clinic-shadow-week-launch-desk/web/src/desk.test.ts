import { expect, test } from "vitest";
import { added, day, headline, load, nextUp, share, stands } from "./desk";
import type { Clinic } from "./types";

const clinic = (x: Partial<Clinic>): Clinic => ({
  clinic: "Elm", decision: "Hold", total: 40, booked: 30, wrong: 0, missed: 0, to_staff: 10, agrees: 30, corrected: 0, failed: [], bound: 9.5, questions: [], needed: [],
  more_days: 0, go_live: "2027-03-15", answer_by: "2027-03-11", planned_due: "2027-03-11", changes: [], calls: [], answered: [], ...x,
});

test("the headline counts who goes on the planned day", () => {
  expect(headline([clinic({ decision: "Go" }), clinic({}), clinic({})], "2027-03-15")).toBe("1 of 3 clinics can go live on Monday, March 15");
  expect(headline([clinic({ decision: "Go" })], "2027-03-15")).toBe("The only clinic can go live on Monday, March 15");
  expect(headline([clinic({ decision: "Go" }), clinic({ decision: "Go" })], "2027-03-15")).toBe("All 2 clinics can go live on Monday, March 15");
});

test("a hold says what stands in the way and what it depends on", () => {
  expect(stands(clinic({ decision: "Go", needed: [] }))).toBe("Inside every limit");
  expect(stands(clinic({ failed: ["wrong"], needed: ["a"] }))).toBe("1 answer, due Thursday, March 11");
  expect(stands(clinic({ failed: ["calls"], needed: [], more_days: 3 }))).toBe("3 more working days of calls");
  expect(stands(clinic({ failed: ["calls", "wrong"], needed: ["a", "b"], more_days: 1 }))).toBe("2 answers, due Thursday, March 11, and 1 more working day of calls");
  expect(stands(clinic({ failed: ["wrong"], needed: null }))).toBe("The open questions alone are not enough");
});

test("the start button names a clinic that an answer can move", () => {
  const all = [clinic({ clinic: "A", decision: "Go" }), clinic({ clinic: "B", more_days: 3 }), clinic({ clinic: "C", needed: null }), clinic({ clinic: "D", needed: ["q"] })];
  expect(nextUp(all)?.clinic).toBe("D");
  expect(nextUp(all.slice(0, 3))).toBeUndefined();
});

test("a second nurse phrase keeps the first", () => {
  expect(added({ who: "staff", value: "a b", sign_off: "KA" }, { who: "staff", value: "c d", sign_off: "KA" }).value).toBe("a b, c d");
  expect(added(undefined, { who: "staff", value: "c d", sign_off: "KA" }).value).toBe("c d");
  expect(added({ who: "staff", value: "Physical" }, { who: "staff", value: "Follow-up" }).value).toBe("Follow-up");
});

test("shares and days", () => {
  expect(share(1, 40)).toBe("2.5%");
  expect(share(0, 0)).toBe("0%");
  expect(day("2027-03-15")).toBe("Monday, March 15");
  expect(day(null)).toBe("No date yet");
});

test("damaged saved answers are ignored", () => {
  for (const raw of [null, "{", "[]", '{"answers":[]}', '{"answers":{"a":{"who":"me"}},"settings":{}}']) expect(load(raw)).toBeNull();
  const ok = { answers: { a: { who: "staff" } }, settings: { today: "2027-03-09", go_live: "2027-03-15", holidays: [], limits: { min_calls: 30, wrong_pct: 3, staff_pct: 20 } } };
  expect(load(JSON.stringify(ok))).toEqual(ok);
});

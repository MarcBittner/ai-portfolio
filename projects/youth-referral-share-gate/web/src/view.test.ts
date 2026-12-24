import { expect, test } from "vitest";
import type { Decision, Person, Review } from "./api";
import { day, inOutbox, readDraft, summary, time, withReferral } from "./view";

const maya = { name: "Maya" } as Person;
const line = (field: string, sent: boolean, reason = "") => ({ field, label: field, value: "x", sent, reason });
const refer = { tool: "refer", status: "approve", payload: { name: "Maya", phone: "1" }, cutText: null,
  fields: [line("name", true), line("health", false), line("phone", true, "The assistant left it out. Added from the record.")] } as unknown as Decision;
const review = (x: Partial<Review>): Review => ({ safety: { stop: false, words: [] }, decisions: [refer], forgotten: [], safeReply: null, ...x });

test("the sentence at the top counts what was asked and what leaves", () => {
  const s = summary(review({ forgotten: ["food"] }), maya);
  expect(s.title).toBe("The assistant wanted to share two facts about Maya. Two may leave.");
  expect(s.text).toBe("It forgot the request for food.");
});

test("danger comes before everything else", () => {
  const s = summary(review({ safety: { stop: true, words: ["being hurt by someone"] } }), maya);
  expect(s.tone).toBe("stop");
  expect(s.title).toContain("Nothing goes out");
});

test("a draft without a referral says so", () => {
  expect(summary(review({ decisions: [] }), maya).title).toContain("no referral");
});

test("a forgotten request becomes an empty referral that the gate fills in", () => {
  const d = withReferral({ actions: [] }, { id: "food" } as never);
  expect(d.actions).toEqual([{ tool: "refer", partner: "food", fields: {}, note: null }]);
});

test("a broken draft is explained", () => {
  expect(() => readDraft("{")).toThrow("not valid JSON");
  expect(() => readDraft("{}")).toThrow('"actions"');
});

test("the sample clock does not move with the reader's time zone", () => {
  expect(time("2026-03-05T16:10:00")).toBe("Thu 16:10");
  expect(day("2026-09-30")).toBe("September 30, 2026");
});

test("a card that is already in the outbox is not offered again", () => {
  const row = { kind: "refer", personId: "maya", partner: "housing", payload: { phone: "1", name: "Maya" }, status: "unsure" } as never;
  const card = { ...refer, partner: "housing" } as Decision;
  expect(inOutbox([row], "maya", card)).toBe(row);
  expect(inOutbox([row], "dre", card)).toBeUndefined();
  expect(inOutbox([{ ...(row as object), status: "recall" } as never], "maya", card)).toBeUndefined();
});

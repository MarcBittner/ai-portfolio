import { expect, test } from "vitest";
import { add, correction, day, highlight, load, outOfDate } from "./desk";
import type { Check, Given } from "./types";

const given = (id: number, extra: Partial<Given> = {}): Given => ({
  id, question: "How long is the voucher valid?", program: "Vouchers", action_date: "2027-01-12", application_date: null,
  outcome: "answered", answer: "60 days.", quote: "60 days", section: "4.1", title: "Voucher term", source: "Handbook R-100",
  version_id: "4.1 | Handbook R-100", text: "60 days", trail: [], rivals: [], written_by: "rules", model_note: "",
  model_called: false, sent: "", removed: [], plain: null, ...extra,
});
const stale: Check = { state: "Out of date", now_source: "Notice 2027-01", now_text: "120 days" };
const right: Check = { state: "Still right", now_source: "Handbook R-100", now_text: "60 days" };

test("a corrected answer no longer counts as out of date", () => {
  const list = [given(1), given(2), given(3)];
  expect(outOfDate(list, [stale, right, stale])).toEqual([1, 3]);
  const next = add(list, given(0), 1);
  expect(next.map((a) => [a.id, a.correctedBy])).toEqual([[1, 4], [2, undefined], [3, undefined], [4, undefined]]);
  expect(outOfDate(next, [stale, right, stale, right])).toEqual([3]);
});

test("only the newest 200 answers are kept, and numbers are not reused", () => {
  let list: Given[] = [];
  for (let i = 0; i < 205; i++) list = add(list, given(0));
  expect(list.length).toBe(200);
  expect(list.at(-1)!.id).toBe(205);
});

test("the correction names both rules", () => {
  const text = correction(given(4), given(6, { answer: "120 days.", source: "Notice 2027-01" }));
  for (const part of ["answer 4", "Handbook R-100", "60 days.", "Notice 2027-01", "120 days."]) expect(text).toContain(part);
});

test("a quote is found in its text whatever the spacing and case", () => {
  expect(highlight("It is valid for 60 days from issue.", "Valid  for 60 days")).toEqual(["It is ", "valid for 60 days", " from issue."]);
  expect(highlight("Other text.", "missing")).toEqual(["Other text.", "", ""]);
});

test("damaged saved data is ignored", () => {
  for (const raw of [null, "", "{", "[]", '{"notices":1,"answers":[]}', '{"notices":[],"answers":[{"id":"x"}]}']) expect(load(raw)).toBeNull();
  expect(load(JSON.stringify({ notices: ["a"], answers: [given(1)] }))!.answers.length).toBe(1);
});

test("dates read as words", () => {
  expect(day("2027-01-12")).toBe("Jan 12, 2027");
  expect(day("")).toBe("no date");
});

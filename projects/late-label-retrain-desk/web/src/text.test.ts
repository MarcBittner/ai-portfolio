import { expect, test } from "vitest";
import type { Comparison, Review } from "./api";
import { headline, note, plainSays, times, whyNotPlain } from "./text";

const review = {
  as_of: "2026-04-27", window_start: "2026-03-03", window_end: "2026-04-27", finished_only: false, filing_window: 90, tolerance: 0.25,
  overall: { expected_total: 340.4, expected_now: 141.2, seen: 199 },
  verdict: { action: "retrain", why: "Pay later moved.", until: null, segments: ["Pay later"] },
} as unknown as Review;
const words = { name: "Trade disputes", cases: "trades", outcomes: "disputes" };

test("a low plain ratio reads as an alarm in the wrong direction", () => {
  expect(plainSays({ ratio: 0.58, alarm: true })).toBe("Alarm: predicts too many");
  expect(plainSays({ ratio: 1.4, alarm: true })).toBe("Alarm: predicts too few");
  expect(plainSays({ ratio: 1.1, alarm: false })).toBe("No alarm");
});

test("the headline names the segment, or the date to wait for", () => {
  expect(headline(review)).toBe("Retrain. The problem is Pay later");
  expect(headline({ ...review, verdict: { action: "wait", why: "", until: "2026-06-26", segments: [] } })).toBe("Wait until Jun 26, 2026");
});

test("the plain ratio is explained with the numbers on the page", () => {
  const low = { ...review, plain: { ratio: 0.58, alarm: true } } as Review;
  expect(whyNotPlain(low, "disputes")).toContain("Only about 141 of the 340 predicted disputes were due by today, and 199 have come in.");
  expect(whyNotPlain({ ...low, plain: { ratio: 1.1, alarm: false } }, "disputes")).toContain("quiet");
  expect(whyNotPlain({ ...low, finished_only: true }, "disputes")).toBe("");
});

test("the note explains the gap as timing and carries the choice", () => {
  const c = { rows: [{ id: "corrected", name: "Retrain, corrected" }], pick: "corrected", note: "Lowest error." } as unknown as Comparison;
  const text = note(words, review, c, null);
  expect(text).toContain("predicted 340 disputes and have seen 199");
  expect(text).toContain("only about 141 were due by today");
  expect(text).toContain("the choice is: Retrain, corrected.");
});

test("finished cases get no timing excuse, and a refused comparison gives its reason", () => {
  const text = note(words, { ...review, finished_only: true }, { rows: [], pick: null, note: "Nothing is released.", folds: 4 }, null);
  expect(text).not.toContain("due by today");
  expect(text).toContain("Nothing is released.");
});

test("too few cases gives no date, and nothing due yet is said in words", () => {
  expect(headline({ ...review, verdict: { action: "wait", why: "", until: null, segments: [] } })).toBe("Too few cases to judge. Review more weeks");
  expect(times(null)).toBe("none due");
});

test("the plain monitor is not said to hide a problem that nobody has found", () => {
  const quiet = { ...review, plain: { ratio: 1, alarm: false }, verdict: { ...review.verdict, action: "wait" } } as Review;
  expect(whyNotPlain(quiet, "disputes")).not.toContain("hide");
});

test("a plain alarm that is still low after the correction is not blamed on timing alone", () => {
  const low = { ...review, plain: { ratio: 0.3, alarm: true }, overall: { ...review.overall, ratio: 0.6 } } as Review;
  expect(whyNotPlain(low, "disputes")).toContain("Part of that gap");
});

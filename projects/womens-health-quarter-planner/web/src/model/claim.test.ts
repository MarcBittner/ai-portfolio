import { expect, test } from "vitest";
import { readClaim } from "./claim";

const tier = (s: string) => readClaim(s).tier;

test.each([
  "Detects early perimenopause from your temperature.",
  "Screens for PCOS while you sleep",
  "Predicts endometriosis flare-ups",
  "Tells you if you have anemia",
  "Know which days are safe to avoid pregnancy.",
  "Works as natural birth control",
  "So you do not get pregnant",
  "Detects perimenopause. This is not a diagnosis.",
  "Helps treat hot flashes",
  "Diagnoses thyroid disease, not only symptoms",
  "Early detection of preeclampsia",
])("medical: %s", (s) => expect(tier(s)).toBe("medical"));

test.each([
  "Estimates when your next period may start, even when your cycle length varies.",
  "Predicts your next period",
  "Shows how your temperature changes over time, to talk through with your clinician.",
  "Adjusts your cycle view when you use hormonal contraception.",
  "Shows symptom trends. Not intended to diagnose or treat any disease.",
  "Not for use as birth control",
  "Shows how your sleep settles in the months after birth.",
  "Treat yourself to a rest day",
  "",
])("wellness: %s", (s) => expect(tier(s)).toBe("wellness"));

test("the reading quotes the words it reacted to", () => {
  const r = readClaim("Detects early perimenopause from your temperature.");
  expect(r.words).toEqual(["detects", "perimenopause"]);
});

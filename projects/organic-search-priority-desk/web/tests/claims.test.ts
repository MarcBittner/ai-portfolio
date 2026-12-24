import { describe, expect, it } from "vitest";
import { checkClaims } from "../src/core/claims";

const cases: [string, "shop" | "learn", string][] = [
  ["Cures insomnia naturally", "shop", "red"],
  ["Lowers high blood pressure", "shop", "red"],
  ["Helps with type 2 diabetes", "shop", "red"],
  ["Clinically proven electrolyte mix", "shop", "red"],
  ["Supports restful sleep", "shop", "amber"],
  ["Free shipping over $40", "shop", "amber"],
  ["How to reverse type 2 diabetes with fasting", "learn", "red"],
  ["What doctors look for in fatty liver disease", "learn", "amber"],
  ["There is no cure for diabetes", "learn", "amber"],
  ["Low-carb vegetables ranked", "learn", "green"],
  ["Keto flu: what the first week feels like", "learn", "green"],
  ["Signs of magnesium deficiency", "learn", "amber"],
  ["Helps correct a magnesium deficiency", "shop", "amber"],
  ["A secured checkout and treats for dogs", "learn", "green"],
];
describe("claims risk before anything is written", () => {
  it.each(cases)("%s (%s) is %s", (text, section, level) => expect(checkClaims(text, "", section).level).toBe(level));
  it("the page topic alone asks for medical review but never blocks", () => {
    expect(checkClaims("", "early signs of diabetes; cure diabetes", "learn").level).toBe("amber");
  });
  it("a suggested wording passes the same check", () => {
    const r = checkClaims("Cures insomnia and lowers high blood pressure", "", "shop");
    expect(r.suggestion).toBeTruthy();
    expect(checkClaims(r.suggestion!, "", "shop").level).toBe("amber");
  });
});

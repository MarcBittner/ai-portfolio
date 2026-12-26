import { expect, test } from "vitest";
import type { Result, Rule, RuleResult, Start } from "./types";
import { adviceLabel, headline, parseNumber, restore, share, signLabel, startLabel, turnOffLabel } from "./view";

const levels = { review: "Open a case", hold: "Freeze withdrawals" };
const result = (id: string, action: string, best = "hold") =>
  ({ id, best, advice: { action, level: action === "release" ? "hold" : null, why: "" } }) as unknown as RuleResult;

test("a share is rounded down so a missed bar never reads as met", () => {
  expect(share(0.89996)).toBe("89.9%");
  expect(share(0.29)).toBe("29%");
});

test("half-typed and wild numbers are not sent", () => {
  expect(parseNumber("")).toBeNull();
  expect(parseNumber("-3")).toBeNull();
  expect(parseNumber("1e9")).toBeNull();
  expect(parseNumber("4.")).toBe(4);
  expect(parseNumber("101", 0, 100)).toBeNull();
});

test("the headline names the rules by what to do", () => {
  const rules = [{ id: "a", name: "A" }, { id: "b", name: "B" }, { id: "c", name: "C" }, { id: "d", name: "D" }] as Rule[];
  const all = { rules: [result("a", "release"), result("b", "stop"), result("c", "release"), result("d", "fix", "review")] } as Result;
  expect(headline(all, rules)).toBe("Tighten D. Turn off B. Release A and C.");
  expect(headline({ rules: [result("a", "keep")] } as Result, rules)).toBe("Nothing to change this week.");
  expect(headline({ rules: [result("a", "blocked"), result("b", "blocked")] } as Result, rules))
    .toBe("No rule can be judged on these accounts.");
  expect(headline({ rules: [result("a", "keep"), result("b", "blocked")] } as Result, rules))
    .toBe("Nothing to change in the rules that can be judged.");
});

test("a rule that is off and not proven is not told to tighten", () => {
  expect(adviceLabel(result("a", "fix", "shadow"), levels)).toBe("Not proven");
  expect(adviceLabel(result("a", "fix", "review"), levels)).toBe("Tighten first");
});

test("a broken or outdated saved desk falls back to the sample", () => {
  const start = { settings: { analysts: 4 }, rules: [{ id: "a" }] } as Start;
  expect(restore("{broken", start).rules).toEqual([{ id: "a" }]);
  expect(restore(JSON.stringify({ settings: { analysts: 1 }, rules: [{ id: "old" }] }), start).settings.analysts).toBe(4);
  expect(restore(JSON.stringify({ settings: { analysts: 1 }, rules: [{ id: "a" }] }), start).settings.analysts).toBe(1);
});

test("the buttons read as the README names them", () => {
  expect(startLabel("Solver match")).toBe("Start with Solver match");
  expect(signLabel(levels.hold)).toBe("Sign off: Freeze withdrawals");
  expect(turnOffLabel("VPN login")).toBe("Turn off VPN login");
});

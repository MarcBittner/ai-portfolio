import { expect, test } from "vitest";
import { report, teamsInvolved, type Campaign } from "./model";

const campaign = {
  title: "Stolen logins",
  accounts: [{ flags: { security: "x" } }, { flags: { fairplay: "y" } }, { flags: {} }],
  risk: { level: "High", sentence: "Open.", next: "Contain." },
} as unknown as Campaign;

test("counts the teams that hold a piece", () => expect(teamsInvolved(campaign)).toBe(2));

test("writes the register in plain text", () =>
  expect(report({ teams: {}, campaigns: [campaign], decisions: [] })).toContain("HIGH: Stolen logins. Open. Next: Contain."));

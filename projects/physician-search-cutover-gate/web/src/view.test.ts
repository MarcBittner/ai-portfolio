import { expect, test } from "vitest";
import { searchQuery, tone } from "./view";

test("empty filters send nothing", () => {
  expect(searchQuery({ specialty: "", state: "", availableBy: "", sponsorVisa: false })).toBe("");
});

test("filters become API parameters", () => {
  expect(searchQuery({ specialty: "Family Medicine", state: "MO", availableBy: "2027", sponsorVisa: true }))
    .toBe("specialty=Family+Medicine&state=MO&available_by=2027&sponsor_visa=true");
});

test("status colour", () => {
  expect([tone("Blocked"), tone("Needs sign-off"), tone("Ready to cut over")]).toEqual(["bad", "warn", "good"]);
});

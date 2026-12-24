import { expect, it } from "vitest";
import { addRows, analyse } from "./engine";
import { HOUSE, samples } from "./sample";
import { money, note, reasons, scopeText } from "./words";

const all = samples();
const say = (id: string, late = false) => {
  const s = all.find((x) => x.data.change.id === id)!, d = late ? addRows(s.data, s.late).data : s.data;
  return { a: analyse(d, HOUSE, {}), c: d.change };
};

it("writes money the way a sheet does", () => {
  expect([money(-1_072_400), money(999_600), money(540_203), money(-0.2), money(12)]).toEqual(["−$1.07M", "$1.00M", "$540k", "$0", "$12"]);
});

it("explains a loss from the billing rows", () => {
  const { a, c } = say("first-month-9");
  expect(reasons(a, c, HOUSE).join(" ")).toMatch(/full newsletter lose \$\d+k a year\. Businesses already paying there bring in \$\d+k less.*Take it out there now.*still shut/);
});

it("shows no money figure in the note while the data is broken", () => {
  const { a, c } = say("bundle");
  expect(note(a, c, HOUSE, undefined)).not.toContain("Money kept");
  expect(note(a, c, HOUSE, undefined)).toContain("refunds are missing");
  const fixed = say("bundle", true);
  expect(note(fixed.a, fixed.c, HOUSE, undefined)).toContain("Stop and take it out");
});

it("names the buyers a rollout leaves out", () => {
  expect(scopeText({ towns: "room", jobs: ["steady", "news", "unread"] })).toBe("only in towns with room in the newsletter, and not to one-date buyers");
  expect(scopeText({ towns: "all", jobs: [] })).toBe("in every town, to nobody");
});

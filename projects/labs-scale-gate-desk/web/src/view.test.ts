import { expect, test } from "vitest";
import type { Hire, Row } from "./api";
import { group, hireLine, money, place, strip } from "./view";

const row = (x: Partial<Row>): Row => ({
  id: "a", verdict: "transfer", counted: 1, gate: { why: "", checks: [] }, state: "now", why: "", hub: "West", start: 0,
  build_from: 0, live: 3, own_copies: [], value_k: 0, ...x,
});

test("money is read in thousands", () => {
  expect([money(420), money(9054), money(-1189), money(999.7), money(0), money(-0.2)]).toEqual(["$420k", "$9.1M", "-$1.2M", "$1.0M", "$0k", "$0k"]);
});

test("a promise is shown under Start now, whatever the gate says", () => {
  expect(group(row({ verdict: "stop" }), "now")).toBe("now");
  expect(group(row({ verdict: "continue" }), "auto")).toBe("prove");
  expect(group(row({ state: "parked" }), "auto")).toBe("later");
  expect(group(row({}), "stop")).toBe("stop");
});

test("people held for an unproven build are not drawn as a build, and it is never drawn as live", () => {
  const r = row({ verdict: "continue", start: 0, build_from: 2, live: 5 });
  expect(strip(r, false).slice(0, 6)).toEqual(["trial", "trial", "held", "held", "held", ""]);
  expect(strip(row({}), false).slice(0, 5)).toEqual(["build", "build", "build", "live", "live"]);
});

test("months are counted from one for the reader", () => {
  expect(place(row({ start: 2, build_from: 2, live: 6 }))).toBe("starts month\u00a03 West, live month\u00a07");
});

test("an unproven bet is live only if it passes", () => {
  expect(place(row({ start: 0, build_from: 2, live: 5 }))).toContain("if it passes");
});

test("the hire line says when more people do not help", () => {
  const h = (skill: Hire["skill"], gain_k: number): Hire => ({ hub: "East", skill, gain_k, proven: true });
  expect(hireLine([h("qual", 395), h("eng", 0)])).toContain("validation engineer in East is worth $395k");
  expect(hireLine([h("qual", 0)])).toContain("changes nothing");
});

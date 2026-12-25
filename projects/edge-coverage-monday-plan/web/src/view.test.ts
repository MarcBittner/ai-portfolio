import { expect, test } from "vitest";
import type { Engineer, Fault, Plan, Site, Week } from "./api";
import { blocks, change, headline, percent, status } from "./view";

const fault = (id: string, kind: string): Fault => ({ id, kind, title: kind, fix: "", skill: "edge", days: 0.5, wait: 0, needs_eu: false, cams: 1, daily: 24, starts: 0, starts_at: "", since_hours: 0, sites: { s1: { evidence: "", lost: 1, starts: 0 } } });
const plan = (more: Partial<Plan>): Plan => ({ lost: 0, broken: 0, proven: true, stopped: {}, left: {}, at_risk: {}, work: {}, customers: {}, ...more });
const site = (more: Partial<Site>): Site => ({ name: "s1", customer: "", region: "", cams: 1, up: true, now: 1, week: 100, faults: [], last: {}, ...more });
const ann: Engineer = { name: "Ann", place: "EU", skills: ["edge"], days: 4 };

test("the ten half days of an engineer", () => {
  const p = plan({ work: { Ann: [{ fault: "heat:s1", first: 0, days: 0.5, back: "Monday 12:00", wait: true }] }, stopped: { Pipeline: 1.5 } });
  const planned = [{ name: "Pipeline", owner: "Ann", days: 3, fixed: false }, { name: "Audit", owner: "Ann", days: 2, fixed: true }];
  expect(blocks(ann, p, planned, [fault("heat:s1", "heat")]).map((b) => [b.kind, b.halves])).toEqual([["fix", 1], ["dated", 4], ["planned", 3], ["away", 2]]);
});

test("a site that is up but blind is not the same as one that is down", () => {
  expect(status(site({ now: 0 }), [])).toBe("blind");
  expect(status(site({ up: false, now: 0 }), [])).toBe("down");
  expect(status(site({ now: 0.6 }), [])).toBe("partly");
  expect(status(site({}), [fault("certificate:x", "certificate")])).toBe("soon");
  expect(status(site({}), [])).toBe("fine");
});

test("a change is told with its reason", () => {
  const f = fault("frozen:eu", "frozen");
  const week = (best: Plan) => ({ best, faults: [f] }) as unknown as Week;
  const before = week(plan({ lost: 100, work: { Ann: [{ fault: f.id, first: 0, days: 1, back: "Monday 17:00", wait: true }] } }));
  const after = week(plan({ lost: 101, broken: 1, left: { [f.id]: "nobody is here" } }));
  expect(change(before, after)).toEqual(["1 more camera hour lost.", "1 more promise broken.", "Frozen picture: not fixed this week, because nobody is here."]);
  expect(change(before, before)).toEqual([]);
});

test("a site that stops after this week is not said to stop in it", () => {
  const late = fault("uplink:s1", "uplink");
  late.sites.s1.starts = 200;
  expect(status(site({}), [late])).toBe("fine");
});

test("the first line says what the tiles say", () => {
  const say = (...sites: Site[]) => Object.values(headline({ sites, faults: [] } as unknown as Week)).filter(Boolean).join(" ");
  expect(say(site({}), site({ now: 0 }), site({ up: false }))).toBe("2 of 3 sites are up. 1 of them is not watching.");
  expect(say(site({}), site({ now: 0.6 }))).toBe("2 of 2 sites are up. 1 of them loses some footage.");
  expect(say(site({ now: 0 }))).toBe("1 of 1 site is up. It is not watching.");
  expect(say(site({}), site({}))).toBe("2 of 2 sites are up. They are all watching.");
  expect(say(site({ up: false }))).toBe("0 of 1 site is up.");
});

test("a broken promise is not rounded up to a kept one", () => {
  expect([percent(92.97), percent(93), percent(93.3), percent(100)]).toEqual(["92.9%", "93.0%", "93.3%", "100.0%"]);
});

import { describe, expect, it } from "vitest";
import { applyTicket, playWeek } from "./engine/apply";
import { checkWork } from "./engine/check";
import { buildModel } from "./engine/graph";
import { parseFiles } from "./engine/parse";
import { makePlan, moreHours } from "./engine/plan";
import { addHours, recheck } from "./labels";
import { mondayOf, read, replan, restore, START, tabOf } from "./state";

describe("the guided path, by its buttons", () => {
  it("offers the buttons the guide names, and ends at zero", () => {
    const world = parseFiles(START.files), model = buildModel(world);
    expect(moreHours(world, model, START.hours, {}, START.monday).map((x) => addHours(x.extra, x.team))).toContain("Add 1 IT hour");
    const plan = makePlan(world, model, { ...START.hours, IT: 7 }, {}, START.monday);
    let files = playWeek(START.files, plan.chosen, START.monday);
    const left = checkWork(parseFiles(files), world).items.filter((x) => x.state !== "proven");
    expect(left.map(recheck).sort()).toEqual(["Finish SEC-203 and check again", "Scan again for SEC-192 and check again"]);
    for (const x of left) files = applyTicket(files, x.ticket, "2027-01-16");
    expect(checkWork(parseFiles(files), world).after.customers).toBe(0);
  });
});

describe("a reload", () => {
  it("brings the reader's work back", () => {
    const s = { ...START, hours: { Engineering: 3 }, pins: { "SEC-181": "must" as const } };
    expect(restore(JSON.stringify(s))).toEqual(s);
  });
  it("falls back to the sample when the memory is empty, broken or unreadable", () => {
    for (const bad of [null, "", "{", "{}", JSON.stringify({ ...START, files: { ...START.files, "iam.json": "{" } }), JSON.stringify({ ...START, monday: "soon" })]) expect(restore(bad)).toBe(START);
  });
});

it("plans from the Monday of the chosen week", () => {
  expect(["2027-01-11", "2027-01-13", "2027-01-17"].map(mondayOf)).toEqual(["2027-01-11", "2027-01-11", "2027-01-11"]);
});

it("turns odd shapes into a message, not a crash", () => {
  for (const text of ['{"Reservations":[{"Instances":[{"InstanceId":"i","Tags":5}]}]}', '{"Reservations":{}}', "null", '{"Reservations":[{"Instances":[{}]}]}']) {
    const r = read({ ...START.files, "instances.json": text });
    expect("world" in r || r.message.length > 10).toBe(true);
  }
});

it("forgets a played week when the plan changes, but keeps files the reader brought", () => {
  const friday = { files: START.files, played: true };
  expect(replan({ ...START, friday }, { hours: { IT: 7 } })).toMatchObject({ hours: { IT: 7 }, friday: null });
  expect(replan({ ...START, friday }, { hours: { ...START.hours } }).friday).toBe(friday);
  expect(replan({ ...START, friday: { ...friday, played: false } }, { pins: { "SEC-181": "must" } }).friday).not.toBeNull();
});

it("shows the plan for an address it does not know", () => {
  expect(["#check", "", "#nothing", "#toString", "#constructor"].map(tabOf)).toEqual(["check", "plan", "plan", "plan", "plan"]);
});

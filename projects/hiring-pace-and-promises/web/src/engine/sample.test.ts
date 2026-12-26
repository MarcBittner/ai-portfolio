import { describe, expect, it } from "vitest";
import { applyLever, findLevers, forecastOf, makeOption, mondayList } from "./options";
import { writeNote } from "./note";
import { teamSlice } from "./planner";
import { slip } from "./team";
import { samplePlan } from "./sample";

const plan = samplePlan();
const written = makeOption(plan, "written");
const dates = makeOption(plan, "dates");
const number = makeOption(plan, "number");
const slips = (o: typeof dates) => plan.commitments.filter((c) => c.held).map((c) => slip(forecastOf(o.teams, c)));

describe("the sample shows a real choice", () => {
  it("starts at 24 people and asks for 72", () => {
    expect([written.peopleToday, written.peopleWanted, written.peopleAtTarget]).toEqual([24, 72, 72]);
  });
  it("fails as written", () => {
    expect([written.noBuddy, written.overLimit, written.heldMissed.length]).toEqual([13, 4, 4]);
    expect(written.lines.filter((l) => l.reasons.length)).toHaveLength(31);
    expect(slips(written)).toEqual([3, 4, 4, 3]);
  });
  it("keeps the four held dates with 60 people", () => {
    expect([dates.peopleAtTarget, dates.noBuddy, dates.overLimit, dates.heldMissed.length]).toEqual([60, 0, 0, 0]);
  });
  it("reaches 72 at two weeks on each held date", () => {
    expect([number.peopleAtTarget, number.noBuddy, number.overLimit]).toEqual([72, 0, 0]);
    expect(slips(number)).toEqual([2, 2, 2, 2]);
  });
  it("gives each moved start a reason", () => {
    for (const o of [dates, number])
      for (const l of o.lines) expect(l.reasons.length > 0, `${o.key} ${l.start.id}`).toBe(l.week !== l.start.week);
  });
  it("accounts for each engineer-week: heads less the four costs is what the team delivers", () => {
    const apps = dates.teams["Operator apps"].run.weeks;
    // Week 4: five engineers and R-301 on day one. R-301 learns (1), a buddy gives 0.25, upkeep is 1.
    // R-303 starts in week 16, so its interviews are in weeks 8 to 11; R-302 starts in week 13: weeks 5 to 8.
    expect(apps[4]).toMatchObject({ heads: 6, learning: 1, buddying: 0.25, interviews: 0, upkeep: 1 });
    expect(apps[8].interviews).toBe(1);
  });
});

describe("advice", () => {
  it("promises the same gain that the change brings", async () => {
    const { levers, price } = await findLevers(plan, dates);
    expect(levers.slice(0, 2)).toMatchObject([{ id: "two-a-buddy", gain: 12 }, { id: "release-P-3", gain: 5 }]);
    expect(price["P-3"]).toBe(5);
    for (const l of levers) {
      const next = applyLever(plan, l.change);
      const same = plan.teams.filter((t) => JSON.stringify(teamSlice(next, t.name)) === JSON.stringify(teamSlice(plan, t.name)));
      const ready = Object.fromEntries(same.map((t) => [t.name, dates.teams[t.name]]));
      expect(makeOption(next, "dates", ready).peopleAtTarget - dates.peopleAtTarget, l.id).toBe(l.gain);
    }
  }, 60_000);
  it("does not offer a buddy more new people than one week can hold", async () => {
    const heavy = { ...plan, rules: { ...plan.rules, buddyShare: 0.6 } };
    const { levers } = await findLevers(heavy, makeOption(heavy, "dates"));
    expect(levers.map((l) => l.id)).not.toContain("two-a-buddy");
  }, 60_000);
  it("sorts the next four weeks into open, wait and leave alone", () => {
    const m = mondayList(plan, dates);
    expect(m.openNow.map((l) => l.start.id)).toEqual(["R-407"]);
    expect(m.wait.map((l) => l.start.id)).toContain("R-105");
    expect(m.wait.every((l) => l.reasons.length > 0)).toBe(true);
  });
  it("writes a note with the numbers of the chosen option", () => {
    const note = writeNote(plan, dates, number);
    expect(note).toContain("24 today, 60 by Jan 3, 2028. The plan asks for 72.");
    expect(note).toContain("72 people by then, 4 of 4 held dates missed");
    expect(note).toContain("Partner data feeds (Data services, held): due Jul 30, 2027, ends Jul 30, 2027");
  });
});

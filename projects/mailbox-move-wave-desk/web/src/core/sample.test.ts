import { describe, expect, it } from "vitest";
import { SAMPLE, SAMPLE_CONFIG } from "../sample";
import { buildEstate } from "./estate";
import { nightOptions } from "./night";
import { solve } from "./planner";
import { review, type Waves } from "./rules";

/** The figures the README quotes for the guided path. */
describe("the sample", () => {
  const e = buildEstate(SAMPLE);
  const given: Waves = Object.fromEntries(e.mailboxes.map((m) => [m.address, m.fileWave!]));
  const planned = solve(e, SAMPLE_CONFIG, given).waves!;
  it("locks 89 people out by department and 44 when regrouped", () => {
    const before = review(e, SAMPLE_CONFIG, given), after = review(e, SAMPLE_CONFIG, planned);
    expect([before.people.length, before.cost.toFixed(1)]).toEqual([89, "428.1"]);
    expect([after.people.length, after.cost.toFixed(1)]).toEqual([44, "68.4"]);
    expect(after.broken).toEqual([]);
  });
  it("holds the whole team back when Helpdesk fails", () => {
    const { options, best } = nightOptions(e, SAMPLE_CONFIG, planned, ["helpdesk@aerofab.example"]);
    expect(best).toBe("group");
    expect(options.find((o) => o.id === "group")!.heldPeople).toBe(8);
  });
  it("finds places over many one-person weekends, however much an overfull one would save", () => {
    const cfg = { ...SAMPLE_CONFIG, pilot: 1, later: 1, weekends: 118 };
    const s = solve(e, cfg, given);
    expect(s.conflicts).toEqual([]);
    expect(review(e, cfg, s.waves!).broken).toEqual([]);
  });
});

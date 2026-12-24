import { describe, expect, it } from "vitest";
import { counterOffer, sayChange } from "../src/core/counter";
import { evaluate, viewLosses, withRequest } from "../src/core/evaluate";
import { issue } from "../src/core/issue";
import { sample } from "../src/core/sample";
import { search } from "../src/core/search";
import { freshDesk, readDesk } from "../src/core/store";

const all = (p = sample()) => p.requests.map((r) => r.id);
const failed = (ids: string[], p = sample()) => evaluate(p, ids).checks.filter((c) => !c.ok).map((c) => c.id);

describe("the sample venue", () => {
  it("passes before any request, and fails six checks with all eight in", () => {
    expect(failed([])).toEqual([]);
    expect(failed(all())).toEqual(["lane", "tents", "exits", "seats", "budget", "reviews"]);
  });
  it("gets the camera in once it is lowered, because Ticketing then has nothing to sign", () => {
    const p = sample();
    const best = search(p).best.ids;
    expect(best).toEqual(["CR-22", "CR-25", "CR-26", "CR-27"]);
    const c = counterOffer(p, "CR-24", best);
    expect(c.found).toBe(true);
    if (!c.found) return;
    expect(sayChange(p.plan, p.requests[3].ops, c.ops)).toBe("Main camera platform: lower it from 8 to 6.5 ft.");
    const day = (q: typeof p) => evaluate(q, ["CR-24"]).reviews.find((r) => r.id === "federation")!;
    expect(day(p).startDay).toBe(8);
    const q = withRequest(p, "CR-24", c.ops);
    expect(day(q).startDay).toBe(6);
    expect(viewLosses(evaluate(p, best).analysis, evaluate(q, [...best, "CR-24"]).analysis)).toEqual(["North accessible deck: 8 more wheelchair spaces without a full view."]);
  });
});

describe("issuing a decision", () => {
  it("refuses a package that fails", () => {
    expect(() => issue(sample(), all())).toThrow(/fails/);
  });
  it("moves the plan on, spends the money and keeps what was sent back", () => {
    const p = sample();
    const s = search(p);
    const d = issue(p, s.best.ids, s.out);
    expect(d.project.revision).toBe(15);
    expect(d.project.brief.contingency).toBe(215_000 - s.best.cost);
    expect(d.project.requests.map((r) => r.id)).toEqual(["CR-21", "CR-23", "CR-24", "CR-28"]);
    expect(d.text).toContain("CR-23 Backup generator beside the north stand (Energy). It would break: Fire lanes clear (with CR-22).");
    expect(evaluate(d.project, []).ok).toBe(true);
    expect(p.revision).toBe(14);
  });
});

describe("the reasons in the record", () => {
  it("names the broken check for a refused request, also when the reader issues a package of their own", () => {
    const text = issue(sample(), ["CR-22", "CR-25"]).text;
    expect(text).toContain("CR-23 Backup generator beside the north stand (Energy). It would break: Fire lanes clear.");
    expect(text).toContain("CR-27 Athlete call room at the field corner (Sport). It passes with this package. Left out by choice.");
  });
  it("does not call the money before the decision and after it by the same name", () => {
    const text = issue(sample(), ["CR-25"]).text;
    expect(text).toContain("Cost within contingency: $5,400 ($215,000 available)");
    expect(text).toContain("Contingency left $209,600.");
  });
});

describe("a saved desk", () => {
  it("comes back as it was", () => {
    const d = freshDesk();
    expect(readDesk(JSON.stringify(d))).toEqual(d);
  });
  it("is dropped when it is damaged", () => {
    const bad = freshDesk();
    bad.project.plan[1].w = -5;
    expect(readDesk(JSON.stringify(bad))).toBeNull();
    const nan = JSON.stringify(freshDesk()).replace('"contingency":215000', '"contingency":null');
    for (const raw of ["", "{", "{}", "null", "[]", nan]) expect(readDesk(raw)).toBeNull();
  });
});

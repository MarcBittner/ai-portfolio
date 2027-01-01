import { describe, expect, it } from "vitest";
import { applyTicket, playWeek } from "./apply";
import { briefText } from "./brief";
import { checkWork } from "./check";
import { buildModel, chain, customersOf, outcome } from "./graph";
import { parseFiles, type Files } from "./parse";
import { greedy, makePlan, moreHours, type Hours } from "./plan";
import { SAMPLE, SAMPLE_HOURS, SAMPLE_MONDAY } from "./sample";

const world = parseFiles(SAMPLE);
const model = buildModel(world);
const plan = (hours: Hours = SAMPLE_HOURS, pins = {}) => makePlan(world, model, hours, pins, SAMPLE_MONDAY);
const ids = (xs: { id: string }[]) => xs.map((x) => x.id);
const done = (...t: string[]) => outcome(model, new Set(t));

// Worked out on paper from the files before the code existed:
//   render-1, render-2 -> export files (99) and support attachments (96)
//   build-1 -> deploy role -> app-1 -> project database (218), and through the renderers both file stores
//   support-desk -> support attachments (96); contract-analyst -> analytics role -> reporting database (81)
//   docs-1 is open but holds no right to customer data; finance-lead is stopped by the MFA condition;
//   backups are stopped by an explicit deny; batch-1 answers only the office network.
describe("the sample company, worked out by hand", () => {
  it("finds the nine open routes and no other", () => {
    expect(done().routes.map((r) => `${r.door} > ${r.store}`).sort()).toEqual([
      "build-1 > Export files", "build-1 > Project database", "build-1 > Support attachments",
      "contract-analyst > Reporting database",
      "render-1 > Export files", "render-1 > Support attachments",
      "render-2 > Export files", "render-2 > Support attachments",
      "support-desk > Support attachments",
    ]);
  });
  it("takes seven steps from the build server to the project database", () => {
    expect(chain(model, { door: "build-1", store: "Project database" })).toHaveLength(7);
  });
  it("counts a customer once, however many stores hold their data", () => {
    expect(customersOf(model, done().stores)).toBe(218);
    expect(customersOf(model, done("SEC-203", "SEC-208").stores)).toBe(195);
    expect(customersOf(model, done("SEC-192", "SEC-195", "SEC-211").stores)).toBe(81);
    expect(customersOf(model, done("SEC-192", "SEC-203", "SEC-211", "SEC-212").stores)).toBe(0);
  });
  it("chooses what an exact hand search chooses with 14, 6 and 6 hours", () => {
    const p = plan();
    expect(ids(p.chosen)).toEqual(["SEC-192", "SEC-203", "SEC-211", "SEC-214", "SEC-217", "SEC-220"]);
    expect(p.after.customers).toBe(81);
    expect(ids(p.exceptions)).toEqual(["SEC-181", "SEC-184", "SEC-187"]);
  });
  it("swaps the port ticket for the patch when Engineering has two more hours", () => {
    const p = plan({ ...SAMPLE_HOURS, Engineering: 16 });
    expect(ids(p.chosen)).toContain("SEC-195");
    expect(ids(p.chosen)).toContain("SEC-208");
    expect(ids(p.chosen)).not.toContain("SEC-203");
    expect(p.after.customers).toBe(0);
  });
  it("pays for one more IT hour with one more exception", () => {
    const p = plan({ ...SAMPLE_HOURS, IT: 7 });
    expect(p.after.customers).toBe(0);
    expect(ids(p.exceptions)).toEqual(["SEC-181", "SEC-184", "SEC-187", "SEC-214"]);
  });
  it("shows that the same hours spent by score or by due date protect nobody", () => {
    expect(customersOf(model, greedy(world, model, SAMPLE_HOURS, "score").stores)).toBe(218);
    expect(customersOf(model, greedy(world, model, SAMPLE_HOURS, "due").stores)).toBe(218);
  });
  it("finds the least extra hours per team that change the number", () => {
    const m = moreHours(world, model, SAMPLE_HOURS, {}, SAMPLE_MONDAY);
    expect(m.map((x) => [x.team, x.extra, x.customers])).toEqual([["Engineering", 2, 0], ["IT", 1, 0], ["SRE", 2, 0]]);
  });
  it("tells why each ticket waits", () => {
    const why = Object.fromEntries(plan().tickets.map((t) => [t.id, t.reason]));
    expect(why["SEC-181"]).toMatch(/No outsider can get to this flaw/);
    expect(why["SEC-184"]).toMatch(/nothing behind it holds customer data/);
    expect(why["SEC-195"]).toMatch(/already cut/);
    expect(why["SEC-212"]).toMatch(/needs 5 IT hours/);
    expect(why["SEC-203"]).toMatch(/Without it 218 customers/);
  });
});

describe("pins", () => {
  it("obeys must do and not this week, and shows the price", () => {
    const p = plan(SAMPLE_HOURS, { "SEC-181": "must" });
    expect(ids(p.chosen)).toContain("SEC-181");
    expect(p.after.customers).toBe(122); // export files and reporting database stay open: cars 58, medical 41, aircraft 23
  });
  it("says when the must-do tickets do not fit", () => {
    const p = plan(SAMPLE_HOURS, { "SEC-181": "must", "SEC-184": "must" });
    expect(p.problem).toMatch(/need 20 Engineering hours and there are 14/);
  });
  it("never plans a ticket that is held", () => {
    expect(ids(plan(SAMPLE_HOURS, { "SEC-203": "hold" }).chosen)).not.toContain("SEC-203");
  });
});

describe("the plan against a search of every choice", () => {
  it("is never beaten, for many hour budgets", () => {
    const open = world.tickets.filter((t) => t.status !== "done");
    const all: { set: Set<string>; use: Hours }[] = [];
    for (let m = 0; m < 1 << open.length; m++) {
      const use: Hours = {};
      const set = new Set<string>();
      open.forEach((t, i) => { if (m >> i & 1) { set.add(t.id); use[t.team] = (use[t.team] ?? 0) + t.hours; } });
      all.push({ set, use });
    }
    const seen = new Map<string, [number, number]>();
    const value = (s: Set<string>): [number, number] => {
      const key = [...s].filter((x) => model.relevant.has(x)).join();
      if (!seen.has(key)) { const o = outcome(model, s); seen.set(key, [customersOf(model, o.stores), o.routes.length]); }
      return seen.get(key)!;
    };
    const late = (s: Set<string>) => open.filter((t) => t.due <= "2027-01-15" && !s.has(t.id)).length;
    for (const [e, s, i] of [[14, 6, 6], [0, 0, 0], [6, 2, 2], [10, 8, 5], [16, 6, 2], [40, 40, 40], [12, 3, 7]]) {
      const hours = { Engineering: e, SRE: s, IT: i };
      let best = [Infinity, 0, 0];
      for (const { set, use } of all) {
        if ((use.Engineering ?? 0) > e || (use.SRE ?? 0) > s || (use.IT ?? 0) > i) continue;
        const v = [...value(set), late(set)];
        if (v[0] - best[0] || v[1] - best[1] || v[2] - best[2]) if ((v[0] - best[0] || v[1] - best[1] || v[2] - best[2]) < 0) best = v;
      }
      const p = plan(hours);
      expect([p.after.customers, p.after.routes.length, p.exceptions.length]).toEqual(best);
    }
  });
});

describe("the plan is proven on the files themselves", () => {
  it("gives the same number when the tickets are applied to a copy of the files", () => {
    for (const t of [["SEC-203"], ["SEC-206", "SEC-217"], ["SEC-192", "SEC-208"], ids(plan().chosen)]) {
      let files: Files = SAMPLE;
      for (const id of t) files = applyTicket(files, world.tickets.find((x) => x.id === id)!, "2027-01-15");
      expect(outcome(buildModel(parseFiles(files)), new Set()).stores.sort()).toEqual(done(...t).stores.sort());
    }
  });
});

describe("done on the ticket, open in the files", () => {
  const week = playWeek(SAMPLE, plan().chosen, SAMPLE_MONDAY);
  const report = checkWork(parseFiles(week), world);
  const verdict = (id: string, r = report) => r.items.find((x) => x.ticket.id === id)!;
  it("catches the port that was closed for IPv4 only", () => {
    expect(verdict("SEC-203").state).toBe("open");
    expect(verdict("SEC-203").evidence).toContain("::/0");
  });
  it("does not accept a patch the scanner has not looked at since", () => {
    expect(verdict("SEC-192").state).toBe("unproven");
    expect(verdict("SEC-192").evidence).toContain("render-2");
  });
  it("accepts the others", () => {
    for (const id of ["SEC-211", "SEC-214", "SEC-217", "SEC-220"]) expect(verdict(id).state).toBe("proven");
  });
  it("counts what is really open: the build server still opens the project database", () => {
    expect(report.after.customers).toBe(218);
  });
  it("comes back to the planned number once both are finished", () => {
    let files = applyTicket(week, verdict("SEC-203").ticket, "2027-01-16");
    expect(checkWork(parseFiles(files), world).after.customers).toBe(122);
    files = applyTicket(files, verdict("SEC-192").ticket, "2027-01-16");
    const r = checkWork(parseFiles(files), world);
    expect(r.items.every((x) => x.state === "proven")).toBe(true);
    expect(r.after.customers).toBe(81);
  });
});

describe("the brief", () => {
  it("names the decision, the open risk and the exceptions with the plan's own numbers", () => {
    const text = briefText(world, model, plan(), moreHours(world, model, SAMPLE_HOURS, {}, SAMPLE_MONDAY), null);
    expect(text).toMatch(/218 of 218 customers[^]*it is 81/);
    expect(text).toContain("SEC-187");
    expect(text).toMatch(/1 more IT hour/);
  });
  it("does not promise the planned number while the check finds a higher one", () => {
    const p = plan({ ...SAMPLE_HOURS, IT: 7 });
    const report = checkWork(parseFiles(playWeek(SAMPLE, p.chosen, SAMPLE_MONDAY)), world);
    const first = briefText(world, model, p, [], report).split("\n")[3];
    expect(first).toMatch(/218/);
    expect(first).toMatch(/SEC-192 and SEC-203/);
    expect(first).not.toMatch(/No customer/);
  });
  it("names planned tickets that nobody reported done, not an unknown route", () => {
    const p = plan();
    const text = briefText(world, model, p, [], checkWork(world, world));
    expect(text.split("\n")[3]).toMatch(/^Report 218 .*SEC-203/);
    expect(text).not.toContain("did not count on");
    expect(text).toContain("SEC-203 was planned and is not reported done.");
  });
});

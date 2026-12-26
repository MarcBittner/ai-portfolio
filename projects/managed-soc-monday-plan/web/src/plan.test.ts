import { describe, expect, it } from "vitest";
import { allPlans, findPlan, proveSteps, stress } from "./find.ts";
import { checkReplay, clockChange, groupRepeats, noisyRules, PER_MONTH, pct, Week } from "./plan.ts";
import { readBook } from "./parse.ts";
import { SAMPLE, SAMPLE_WEEK } from "./sample.ts";
import { MINUTE, toUtc } from "./time.ts";
import { DEFAULTS, NO_CHANGE } from "./types.ts";
import type { Alert, Book, Client, Plan, Shift } from "./types.ts";

const LOG = "2026-11-02";
const go = async () => true;
let next = 0;
const alert = (client: string, wall: number, severity: number, minutes: number, more: Partial<Alert> = {}): Alert => {
  const opened = toUtc(LOG, wall, "America/New_York");
  return { id: `T-${++next}`, client, wall, opened, severity, minutes, rule: "r", entity: `e${next}`, incident: false, pickedUp: null, ...more };
};
const client = (name: string, more: Partial<Client> = {}): Client => ({
  name, planned: false, usOnly: false, fee: 10_000, platformCost: 1000, target: 95, sla: [15, 30, 480, 1440], renewal: "", ...more,
});
const shift = (more: Partial<Shift> = {}): Shift => ({
  name: "Day", site: "US", us: true, zone: "America/New_York", start: 480, hours: 8, days: [true, true, true, true, true, true, true], heads: 1, rate: 30, ...more,
});
const book = (alerts: Alert[], clients: Client[], shifts: Shift[]): Book => ({ logWeek: LOG, alerts, clients, shifts });
const open = { ...DEFAULTS, queueMinutes: 60, marginFloor: -1000 };
const plan = (p: Partial<Plan>): Plan => ({ ...NO_CHANGE, ...p });

describe("why an alert was late", () => {
  const people = [shift({ start: 480 }), shift({ name: "Other", us: false, site: "Other", start: 0, hours: 4 })];
  const clients = [client("Open"), client("Strict", { usOnly: true })];

  it("tells an empty desk from a desk that may not touch the client and from a busy one", () => {
    const b = book([
      alert("Strict", 60, 1, 5), // 01:00, only the other site is on
      alert("Open", 300, 1, 5), // 05:00, nobody until 08:00
      alert("Open", 600, 1, 60), // 10:00, taken at once
      alert("Open", 610, 1, 5), // 10:10, waits until 11:00
    ], clients, people);
    const r = new Week(b, open, LOG).evaluate();
    expect(r.verdicts.map((v) => v.cause)).toEqual(["us-only", "nobody", null, "busy"]);
    expect(r.causes).toEqual({ nobody: 1, "us-only": 1, busy: 1 });
  });
});

describe("a gap that ends inside the allowed time", () => {
  it("blames the empty desk when it took at least half of that time", () => {
    // The desk opens at 08:00 with a 90 minute alert in front. A High is due 30 minutes after it opened.
    const b = book([alert("A", 420, 1, 90), alert("A", 465, 1, 5), alert("A", 466, 1, 5)], [client("A")], [shift()]);
    const causes = new Week(b, open, LOG).evaluate().verdicts.map((v) => v.cause);
    // 07:45 to 08:15 is half empty; 07:46 to 08:16 is empty for 14 of 30 minutes.
    expect(causes).toEqual(["nobody", "nobody", "busy"]);
  });
});

describe("money", () => {
  // 1 head, 8 hours, 7 days at $30 is $1,680 a week and $7,280 a month.
  const one = [client("A")];
  const day = [shift()];

  it("counts fee, platform, staff and no credit when the contract is met", () => {
    const r = new Week(book([alert("A", 500, 1, 5)], one, day), open, LOG).evaluate();
    expect(r.margin).toBeCloseTo(10_000 - 1000 - 7280);
  });

  it("owes the small credit just under the contract and the large one more than five points under", () => {
    const quiet = Array.from({ length: 9 }, (_, i) => alert("A", 1440 + 500 + i * 30, 1, 5));
    const late = alert("A", 60, 1, 5);
    const run = (alerts: Alert[], target: number) => new Week(book(alerts, [client("A", { target })], day), open, LOG).evaluate();
    // 9 of 10 in time is 90%.
    expect(run([late, ...quiet], 95).clients[0].credit).toBe(500);
    expect(run([late, ...quiet], 96).clients[0].credit).toBe(1000);
    expect(run([late, ...quiet], 90).clients[0].credit).toBe(0);
  });

  it("prices each change", () => {
    const b = book([alert("A", 500, 1, 5)], [...one, client("New", { planned: true, fee: 8000 })], day);
    const w = new Week(b, open, LOG);
    expect(w.night).toEqual({ start: 960, hours: 16 });
    expect(w.cost(plan({ move: { shift: 0, minutes: 60 } }))).toBe(120);
    expect(w.cost(plan({ hire: 0 }))).toBeCloseTo(7280);
    expect(w.cost(plan({ night: "on-call" }))).toBeCloseTo(16 * 7 * 22 * PER_MONTH);
    expect(w.cost(plan({ hold: ["New"] }))).toBe(7000);
    const before = w.evaluate();
    const held = w.evaluate(plan({ hold: ["New"] }));
    expect(before.margin - held.margin).toBeCloseTo(7000);
  });

  it("never rounds a miss up to a pass", () => {
    expect(pct(94.97)).toBe("94.9%");
    expect(pct(95)).toBe("95.0%");
  });
});

describe("grouping repeats", () => {
  const rows = (outcome: boolean) => [
    alert("A", 600, 1, 5, { rule: "Travel", entity: "u1" }),
    alert("A", 630, 1, 5, { rule: "Travel", entity: "u1" }),
    alert("A", 640, 1, 5, { rule: "Travel", entity: "u2" }),
    alert("A", 700, 1, 5, { rule: "Travel", entity: "u1", incident: outcome }),
  ];

  it("joins the same host or user inside the window, counted from the first alert", () => {
    const [a, , c, d] = rows(false);
    const all = [a, alert("A", 630, 1, 5, { rule: "Travel", entity: "u1" }), c, d];
    expect(groupRepeats(all, { client: "A", rule: "Travel", window: 60 }).kept).toEqual([a, c, d]);
    expect(groupRepeats(all, { client: "A", rule: "Travel", window: 120 }).kept).toEqual([a, c]);
  });

  it("names the real incident a longer window would hide, and refuses that plan", () => {
    const alerts = rows(true);
    expect(groupRepeats(alerts, { client: "A", rule: "Travel", window: 60 }).hidden).toEqual([]);
    expect(groupRepeats(alerts, { client: "A", rule: "Travel", window: 240 }).hidden).toEqual([alerts[3]]);
    const w = new Week(book(alerts, [client("A")], [shift()]), open, LOG);
    const r = w.evaluate(plan({ group: { client: "A", rule: "Travel", window: 240 } }));
    expect(r.passes).toBe(false);
    expect(r.problems[0].text).toContain(alerts[3].id);
  });

  it("does not call an incident hidden when the first alert of the group already is one", () => {
    const alerts = rows(true).map((a, i) => (i === 0 ? { ...a, incident: true } : a));
    expect(groupRepeats(alerts, { client: "A", rule: "Travel", window: 240 }).hidden).toEqual([]);
  });

  it("counts the repeats that leave the count, and those whose first alert was picked up too late for them", () => {
    // The desk opens at 08:00. Repeats of 07:20 and 07:50 join the alert of 07:10; a High is due after 30 minutes.
    const alerts = [430, 440, 470].map((at) => alert("A", at, 1, 5, { rule: "Travel", entity: "u1" }));
    const r = new Week(book(alerts, [client("A")], [shift()]), open, LOG).evaluate(plan({ group: { client: "A", rule: "Travel", window: 60 } }));
    expect([r.grouped, r.lateRepeats]).toEqual([2, 1]);
  });

  it("only proposes rules with at least ten repeats", () => {
    const many = (n: number) => Array.from({ length: n }, (_, i) => alert("A", 600 + i, 1, 5, { rule: "Travel", entity: "u" }));
    expect(noisyRules(many(10))).toEqual([]);
    expect(noisyRules(many(11))).toEqual([{ client: "A", rule: "Travel", repeats: 10, minutes: 50 }]);
  });
});

describe("notice periods", () => {
  it("refuses a hire until its notice has passed", () => {
    const b = book([alert("A", 500, 1, 5)], [client("A")], [shift()]);
    const lead = (monday: string) => new Week(b, open, monday).evaluate(plan({ hire: 0 })).problems.map((p) => p.kind);
    expect(lead("2026-12-28")).toEqual(["lead"]); // 7 weeks after the log week ends
    expect(lead("2027-01-04")).toEqual([]); // 8 weeks
  });
});

describe("the clock change", () => {
  const { book: sample } = readBook(SAMPLE);

  it("is found looking back and looking ahead", () => {
    expect(clockChange(sample!.shifts, SAMPLE_WEEK, -1, 56)).toMatchObject({ date: "2026-11-01", shift: -60 });
    expect(clockChange(sample!.shifts, SAMPLE_WEEK, 1, 280)).toMatchObject({ date: "2027-03-14", shift: 60 });
  });

  it("keeps alerts on the Eastern clock in a week with another offset", () => {
    const b = book([alert("A", 500, 1, 5)], [client("A")], [shift()]);
    const v = new Week(b, open, "2027-03-15").evaluate().verdicts[0];
    expect(new Date(v.opened).toISOString()).toBe("2027-03-15T12:20:00.000Z");
  });
});

describe("the sample week", () => {
  const { book: sample } = readBook(SAMPLE);
  const week = new Week(sample!, DEFAULTS, SAMPLE_WEEK);

  it("fails as rostered, and neither one more analyst nor holding the cutover repairs it", () => {
    expect(week.evaluate().clients.filter((c) => c.below)).toHaveLength(5);
    for (const [hire] of sample!.shifts.entries()) expect(week.evaluate(plan({ hire })).clients.some((c) => c.below)).toBe(true);
    expect(week.evaluate(plan({ hold: ["Pellworth Hospital Group"] })).clients.some((c) => c.below)).toBe(true);
  });

  it("finds the same plan as an exhaustive search, and every step of it is needed", async () => {
    const found = (await findPlan(week, go))!;
    const passing = allPlans(week).map((p) => week.evaluate(p)).filter((r) => r.passes);
    expect(found.best.passes).toBe(true);
    expect(found.best.cost).toBe(Math.min(...passing.map((r) => r.cost)));
    expect(week.steps(found.best.plan).map((s) => s.key)).toEqual(["move", "group", "night"]);
    for (const s of week.steps(found.best.plan)) expect(week.evaluate(s.without).passes).toBe(false);
    expect(proveSteps(week, found.best.plan).every((p) => p.loses.startsWith("Without it:"))).toBe(true);
    expect([week.evaluate().late, found.best.late]).toEqual([179, 4]);
    expect(found.runnerUp!.cost).toBeLessThan(found.best.cost);
  });

  it("says which plan would pass later when no plan can be ready in time", async () => {
    const soon = new Week(sample!, DEFAULTS, "2026-11-09");
    const found = (await findPlan(soon, go))!;
    expect(found.best.passes).toBe(false);
    expect(found.later!.weeks).toBe(1);
  });

  it("refuses the 4 hour grouping by the incident it would hide", () => {
    const group = { client: "Pellworth Hospital Group", rule: "Impossible travel sign-in", window: 240 };
    expect(week.evaluate(plan({ group })).hidden.map((a) => a.id)).toEqual(["A-0453"]);
    expect(week.evaluate(plan({ group: { ...group, window: 60 } })).hidden).toEqual([]);
  });

  it("needs a US night hire, so 8 weeks, when one US-only client is promised 99%", async () => {
    const clients = sample!.clients.map((c) => (c.name === "Ashcombe Community Hospitals" ? { ...c, target: 99 } : c));
    const found = (await findPlan(new Week({ ...sample!, clients }, DEFAULTS, SAMPLE_WEEK), go))!;
    expect(found.best.passes).toBe(false);
    expect(found.later!.weeks).toBe(8);
    expect(found.later!.result.plan.night).toBe("staffed");
  });

  it("stops when the page asks it to", async () => {
    expect(await findPlan(new Week(manyCopies(sample!), DEFAULTS, SAMPLE_WEEK), async () => false)).toBeNull();
  });

  it("agrees with the recorded pick-up times, and says so when it does not", () => {
    expect(checkReplay(sample!, DEFAULTS).trusted).toBe(true);
    const wrong = { ...sample!, shifts: sample!.shifts.map((s) => ({ ...s, heads: 12 })) };
    expect(checkReplay(wrong, DEFAULTS).trusted).toBe(false);
    const none = { ...sample!, alerts: sample!.alerts.map((a) => ({ ...a, pickedUp: null })) };
    expect(checkReplay(none, DEFAULTS).trusted).toBeNull();
  });

  it("leaves no late repeat out of the count of the plan it finds", async () => {
    const { best } = (await findPlan(week, go))!;
    expect([best.grouped, best.lateRepeats]).toEqual([137, 0]);
  });

  it("does not say that a refused plan holds", async () => {
    const best = (await findPlan(week, go))!.best.plan;
    const hiding = (await stress(week, { ...best, group: { ...best.group!, window: 240 } }, go))!;
    expect(hiding.hidden).toBeGreaterThan(0);
    expect(hiding.holds).toBeLessThanOrEqual(hiding.runs - hiding.hidden);
    const dear = (await stress(new Week(sample!, { ...DEFAULTS, marginFloor: 60 }, SAMPLE_WEEK), best, go))!;
    expect([dear.holds, dear.margin]).toEqual([0, 20]);
  });

  it("gives the same twenty variations every time", async () => {
    const best = (await findPlan(week, go))!.best.plan;
    const a = (await stress(week, best, go))!;
    expect(await stress(week, best, go)).toEqual(a);
    expect([a.holds, a.runs]).toEqual([16, 20]);
    expect(a.holds).toBeGreaterThan((await stress(week, NO_CHANGE, go))!.holds);
  });
});

function manyCopies(b: Book): Book {
  return { ...b, alerts: Array.from({ length: 5 }, (_, n) => b.alerts.map((a) => ({ ...a, id: `${a.id}-${n}`, opened: a.opened + n * MINUTE }))).flat() };
}

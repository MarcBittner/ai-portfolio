import { describe, expect, it } from "vitest";
import { DAY, allAtOnce, feed, judge, makePlan, osOk } from "./engine";
import type { Device, Input, Person, Settings, SignIn } from "./engine";

const NOW = Date.UTC(2026, 0, 5, 6);
const S: Settings = { silentDays: 7, minOs: { macOS: 14, Windows: 11, iOS: 17, Android: 14 }, fixHours: 6, ticketHours: 0.5, desk: { EU: 1, US: 4 }, deadline: 9, pilot: "" };
const person = (id: string, more: Partial<Person> = {}): Person => ({ id, name: id, team: "Sales", region: "EU", kind: "employee", onCall: false, ...more });
const laptop = (owner: string, more: Partial<Device> = {}): Device => ({ serial: `L-${owner}`, owner, company: true, managed: true, os: "macOS 15.2", encrypted: true, lastSeen: NOW - 3600e3, ...more });
const signIn = (p: string, serial = `L-${p}`): SignIn => ({ person: p, app: "Mail", serial, time: NOW - DAY });
/** One person per entry; `null` means the person signs in from a machine nobody has on a list. */
function input(list: [Person, Partial<Device> | null][]): Input {
  return { now: NOW, people: list.map((x) => x[0]), devices: list.flatMap(([p, d]) => (d ? [laptop(p.id, d)] : [])), signIns: list.map(([p, d]) => signIn(p.id, d ? undefined : "HOME-PC")), marks: {} };
}
const one = (p: Partial<Person>, d: Partial<Device> | null) => judge(input([[person("a", p), d], [person("fresh"), {}]]), S)[0]; // a second laptop that reports, so the feed is alive

describe("what happens to one person when the switch goes on", () => {
  it("keeps a healthy managed laptop working", () => expect(one({}, {}).state).toBe("ok"));
  it("locks out each kind of unhealthy laptop, and knows the work to repair it", () => {
    expect(one({}, { lastSeen: NOW - 8 * DAY })).toMatchObject({ state: "out", fix: { hours: 0.1, lead: 0 } });
    expect(one({}, { lastSeen: NOW - 6 * DAY }).state).toBe("ok");
    expect(one({}, { os: "macOS 13.6" })).toMatchObject({ state: "out", fix: { hours: 0.25, lead: 1 } });
    expect(one({}, { encrypted: false })).toMatchObject({ state: "out", fix: { hours: 0.25, lead: 1 } });
    expect(one({}, { managed: false })).toMatchObject({ state: "out", fix: { hours: 0.5, lead: 0 } });
    expect(one({}, { os: "macOS 13.6", lastSeen: NOW - 9 * DAY }).fix!.hours).toBeCloseTo(0.35);
  });
  it("says when a system has no rule, instead of calling it too old", () => {
    expect(one({}, { os: "Ubuntu 22.04" })).toMatchObject({ state: "out", why: "Ubuntu 22.04 is not an allowed system", fix: { hours: 1, lead: 3 } });
    expect(one({}, { os: "" }).why).toBe("the system is not known");
  });
  it("sends a laptop to staff on a private machine, and asks for an exception for a contractor", () => {
    expect(one({}, null)).toMatchObject({ state: "out", fix: { hours: 1, lead: 3 } });
    expect(one({ kind: "contractor" }, null)).toMatchObject({ state: "out", fix: { hours: 0.25, lead: 0 } });
  });
  it("sees that a second healthy laptop saves the day", () => {
    const i = input([[person("a"), { managed: false }]]);
    i.devices.push(laptop("a", { serial: "L-2" })); i.signIns.push(signIn("a", "L-2"));
    expect(judge(i, S)[0].state).toBe("partly");
  });
  it("does not count a laptop that belongs to somebody else", () => {
    const i = input([[person("a"), {}], [person("b"), { managed: false }]]);
    i.signIns.push(signIn("b", "L-a"));
    expect(judge(i, S)[1].state).toBe("out");
  });
  it("treats jobs, emergency accounts and people on call as hard stops", () => {
    expect(one({ kind: "service" }, null)).toMatchObject({ state: "breaks", hard: true, fix: { hours: 2 } });
    expect(one({ kind: "emergency" }, null)).toMatchObject({ state: "breaks", hard: true, fix: { hours: 0 } });
    expect(one({ onCall: true }, { managed: false })).toMatchObject({ state: "out", hard: true });
    expect(one({ onCall: true }, {}).hard).toBe(false);
  });
  it("lists people nobody has seen for 30 days apart, without a ticket on the day", () => {
    const i = input([[person("a"), { managed: false }]]); i.signIns[0].time = NOW - 31 * DAY;
    expect(judge(i, S)[0].state).toBe("away");
  });
  it("believes a mark that says the laptop is repaired or excepted", () => {
    const i = input([[person("a"), { managed: false }], [person("b"), null]]);
    expect(judge({ ...i, marks: { a: "done", b: "exception" } }, S).map((x) => x.state)).toEqual(["ok", "excepted"]);
  });
  it("reads versions by number", () => {
    expect(osOk("macOS 14.0", S)).toBe(true); expect(osOk("Windows 10", S)).toBe(false); expect(osOk("Windows 11 23H2", S)).toBe(true); expect(osOk("Ubuntu 24.04", S)).toBe(false); expect(osOk("iOS 9.3", S)).toBe(false);
  });
});

describe("a device list that has stopped", () => {
  const list = Array.from({ length: 10 }, (_, n) => [person(`p${n}`), { lastSeen: NOW - (9 + n / 10) * DAY }] as [Person, Partial<Device>]);
  it("blames the feed and not ten laptops", () => {
    const i = input(list);
    expect(feed(i)).toMatchObject({ stale: true });
    expect(judge(i, S).filter((x) => x.state === "out")).toHaveLength(0);
    expect(judge(i, S, NOW).filter((x) => x.state === "out")).toHaveLength(10);
  });
  it("trusts the feed when one laptop reported today", () => {
    const i = input([...list, [person("x"), {}]]);
    expect(feed(i).stale).toBe(false);
    expect(judge(i, S).filter((x) => x.state === "out")).toHaveLength(10);
  });
});

describe("the plan", () => {
  const out = (id: string, more: Partial<Person> = {}): [Person, Partial<Device>] => [person(id, more), { managed: false }];
  it("shows what one big switch on Monday would do", () => {
    const i = input([out("a"), out("b"), out("c"), out("d", { region: "US", onCall: true }), [person("e"), {}]]);
    const b = allAtOnce(judge(i, S), S);
    expect(b).toMatchObject({ out: 4, hard: 1 });
    expect(b.regions.find((r) => r.region === "EU")).toMatchObject({ out: 3, needs: 1.5, has: 1 });
  });
  it("repairs only as many before the day as the desk of that region cannot carry", () => {
    // EU desk: 1 hour, half an hour a ticket, so 2 of 3 may wait. One repair of 0.5 h is needed first, so Tuesday.
    const p = makePlan(judge(input([out("a"), out("b"), out("c")]), S), { ...S, fixHours: 0.5 });
    expect(p.waves[0]).toMatchObject({ team: "Sales", day: 1 });
    expect(p.waves[0].first).toHaveLength(1);
    expect(p.waves[0].left).toHaveLength(2);
  });
  it("uses spare hours before the day to repair more", () => {
    const p = makePlan(judge(input([out("a"), out("b"), out("c")]), S), S);
    expect(p.waves[0]).toMatchObject({ day: 1, left: [] });
  });
  it("leaves nobody to a region without a desk", () => {
    const p = makePlan(judge(input([out("a", { region: "India" })]), S), S);
    expect(p.waves[0].left).toEqual([]);
    expect(p.waves[0].line.find((l) => l.region === "India")!.calls).toBe(0);
  });
  it("switches a team without trouble on Monday, one team a day, and waits for a laptop in the post", () => {
    const i = input([[person("a", { team: "Clean" }), {}], [person("b", { team: "Post", onCall: true }), null], out("c", { team: "Quick", onCall: true })]);
    expect(makePlan(judge(i, S), S).waves.map((w) => [w.team, w.day])).toEqual([["Clean", 0], ["Quick", 1], ["Post", 3]]);
  });
  it("starts with the pilot team, then goes from small teams to large ones", () => {
    const crew = (team: string, n: number) => Array.from({ length: n }, (_, k) => [person(`${team}${k}`, { team }), {}] as [Person, Partial<Device>]);
    const l = judge(input([...crew("Large", 9), ...crew("Small", 2), ...crew("Middle", 4)]), S);
    expect(makePlan(l, S).waves.map((w) => w.team)).toEqual(["Small", "Middle", "Large"]);
    expect(makePlan(l, { ...S, pilot: "Middle" }).waves.map((w) => w.team)).toEqual(["Middle", "Small", "Large"]);
  });
  it("prefers the order that locks out fewer people to the order by size", () => {
    // Small has one repair; on Monday there is no time for it, so the clean larger team goes first.
    const i = input([out("s", { team: "Small" }), [person("l1", { team: "Large" }), {}], [person("l2", { team: "Large" }), {}]]);
    expect(makePlan(judge(i, S), S).waves.map((w) => [w.team, w.left.length])).toEqual([["Large", 0], ["Small", 0]]);
  });
  it("covers the most people when the deadline is too near for all", () => {
    const big = Array.from({ length: 10 }, (_, n) => out(`b${n}`, { team: "Big", region: "India" })); // 5 hours
    const small = Array.from({ length: 4 }, (_, n) => out(`s${n}`, { team: "Small", region: "India" })); // 2 hours
    const p = makePlan(judge(input([...big, ...small]), S), { ...S, fixHours: 5, deadline: 1 });
    expect(p.waves.filter((w) => w.day !== null).map((w) => w.team)).toEqual(["Big"]);
    expect(p.late).toEqual(["Small"]);
  });
  it("never plans more repair hours before a day than the team has by then", () => {
    let seed = 5; const r = (n: number) => (seed = (seed * 48271) % 2147483647) % n;
    for (let k = 0; k < 40; k++) {
      const i = input(Array.from({ length: 30 }, (_, n) => [person(`p${n}`, { team: `T${r(5)}`, region: ["EU", "US", "India"][r(3)], onCall: r(6) === 0, kind: r(9) === 0 ? "contractor" : "employee" }), [{}, { managed: false }, { encrypted: false }, null][r(4)] as Partial<Device> | null]));
      const p = makePlan(judge(i, S), S);
      let used = 0;
      for (const w of p.waves.filter((x) => x.day !== null)) {
        used += w.first.reduce((s, x) => s + x.fix!.hours, 0);
        expect(used).toBeLessThanOrEqual(S.fixHours * w.day! + 1e-9);
        expect(w.first.every((x) => x.fix!.lead <= w.day!)).toBe(true);
        expect(w.left.some((x) => x.hard)).toBe(false);
        for (const region of ["EU", "US", "India"]) expect(w.left.filter((x) => x.person.region === region).length * S.ticketHours).toBeLessThanOrEqual(S.desk[region] ?? 0);
      }
    }
  });
});

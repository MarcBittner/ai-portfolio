import assert from "node:assert/strict";
import { test } from "node:test";
import { judge, newcombe, shopResults, zFor } from "../src/rolloutcheck/static/check.mjs";

const GROUPS = ["own", "shared", "forgetful", "old_computer", "terminal"];
const choice = { worst_fall_points: 10, stand_in_days: 90, look_again_days: 14 };
const record = {
  today: "2026-12-31", service: "sign-in", owner: "Priya", stand_in: "Tomas",
  releases: [
    { date: "2026-08-10", code_finished: "2026-08-01", what: "released", by: "Priya" },
    { date: "2026-08-10", code_finished: "2026-08-01", what: "put_back", by: "Tomas" },
    { date: "2026-12-10", code_finished: "2026-12-07", what: "released", by: "Priya" },
  ],
};
const DAYS = ["2026-12-23", "2026-12-24", "2026-12-28", "2026-12-29", "2026-12-30"];

let serial = 0;
function tries(shop, group, arm, day, how, hour = 9) {
  const attempt = `a${++serial}`;
  const at = (s) => new Date(Date.parse(`${day}T00:00:00Z`) + hour * 3600e3 + s * 1000).toISOString();
  const e = (name, s) => ({ name, shop, group, arm, attempt, time: at(s), received: at(s) });
  const out = [e("started", 0)];
  if (how === "abandoned") return out;
  out.push(e("challenge_sent", 1));
  if (how === "fallback") out.push(e("fallback_password", 20));
  else if (arm === "new") out.push(e("assertion_ok", how === "slow" ? 200 : 8));
  out.push(e("signed_in", how === "slow" ? 201 : 25));
  return out;
}

/* cells: { group: { new: [shops, good], old: [shops, good] } } */
function week(cells) {
  const shops = {};
  const events = [];
  let n = 0;
  for (const group of GROUPS) {
    for (const arm of ["new", "old"]) {
      const [count, good] = cells[group]?.[arm] ?? (arm === "new" ? [100, 97] : [400, 372]);
      for (let i = 0; i < count; i++) {
        const shop = `s${++n}`;
        shops[shop] = [group, arm];
        for (const day of DAYS) events.push(...tries(shop, group, arm, day, i < good ? "ok" : "abandoned"));
      }
    }
  }
  const filed = { written: "2026-12-16", groups: GROUPS.map((id) => ({ id, name: id })), shops };
  return { filed, events };
}
const run = (w, next = "all") => judge({ ...w, record, choice, next });
const word = (r, id) => r.groups.find((g) => g.id === id).word;
const broken = { shared: { new: [62, 38], old: [558, 513] } };

test("the range matches a published worked example", () => {
  // A published comparison table, as held in the tests of statsmodels: 7/34 against 1/34.
  const [lo, hi] = newcombe(7, 34, 1, 34, 1.959964);
  assert.ok(Math.abs(lo - 0.019) < 0.005 && Math.abs(hi - 0.34) < 0.005, `${lo} ${hi}`);
});

test("the limit is stricter for five groups", () => {
  assert.ok(Math.abs(zFor(5) - 2.5758) < 0.001);
  assert.ok(Math.abs(zFor(1) - 1.96) < 0.001);
});

test("green total, one group broken: stop, and say which", () => {
  const r = run(week({ own: { new: [600, 597], old: [2400, 2232] }, ...broken }));
  assert.equal(r.verdict, "stop");
  assert.ok(r.total.new >= r.total.old);
  assert.equal(word(r, "shared"), "broken");
  assert.match(r.sentence, /^Stop: .*61 times in 100, before 92\./);
  assert.equal(r.speed.counts, false);
});

test("choice two: without the broken group it is a go, and the waiting shops are counted", () => {
  const r = run(week(broken), "not_shared");
  assert.equal(r.verdict, "go");
  assert.equal(r.speed.counts, true);
  assert.equal(r.waiting.shops, 620);
  assert.equal(r.waiting.owner, "Priya");
  assert.equal(r.waiting.look_again, "2027-01-14");
});

test("choice three: a variant nobody has tried is not yet, with the smallest trial", () => {
  const r = run(week(broken), "password_first");
  assert.equal(r.verdict, "not_yet");
  assert.equal(word(r, "shared"), "cannot tell yet");
  assert.ok(r.trial.shops > 20 && r.trial.shops < 300, String(r.trial.shops));
});

test("nine shops with nine good days cannot be called fine", () => {
  const r = run(week({ terminal: { new: [9, 9], old: [400, 372] } }));
  assert.equal(word(r, "terminal"), "cannot tell yet");
  assert.equal(r.verdict, "not_yet");
  assert.ok(r.groups.find((g) => g.id === "terminal").need > 0);
});

test("one shop that tries 300 times does not decide", () => {
  const w = week({});
  const angry = Object.keys(w.filed.shops).find((s) => w.filed.shops[s].join() === "terminal,new");
  for (let i = 0; i < 300; i++) w.events.push(...tries(angry, "terminal", "new", DAYS[0], "abandoned", 10 + i / 100));
  assert.equal(run(w).verdict, "go");
});

test("only the first try of the day counts, and abandoned, fallback and slow are all not getting in", () => {
  const filed = { groups: GROUPS.map((id) => ({ id })), shops: { a: ["own", "new"], b: ["own", "new"], c: ["own", "new"], d: ["own", "new"] } };
  const events = [
    ...tries("a", "own", "new", DAYS[0], "abandoned"), ...tries("a", "own", "new", DAYS[0], "ok", 11),
    ...tries("b", "own", "new", DAYS[0], "fallback"),
    ...tries("c", "own", "new", DAYS[0], "slow"),
    ...tries("d", "own", "new", DAYS[0], "ok"), ...tries("d", "own", "new", DAYS[0], "abandoned", 11),
  ];
  const got = shopResults(events, filed);
  assert.deepEqual([got.a.good, got.b.good, got.c.good, got.d.good], [false, false, false, true]);
});

test("a shop that gave up and vanished is not counted as getting in", () => {
  const filed = { groups: GROUPS.map((id) => ({ id })), shops: { a: ["own", "new"], x: ["own", "old"] } };
  const events = [
    ...tries("a", "own", "new", DAYS[0], "ok"), ...tries("a", "own", "new", DAYS[1], "abandoned"),
    ...DAYS.flatMap((d) => tries("x", "own", "old", d, "ok")),
  ];
  assert.equal(shopResults(events, filed).a.good, false);
});

test("a fault on one day that hits old and new alike is not blamed on the release", () => {
  const w = week({});
  w.events = w.events.filter((e) => !(e.time.startsWith(DAYS[2]) && e.name !== "started" && Number(e.shop.slice(1)) % 2));
  assert.equal(run(w).verdict, "go");
});

test("a total pulled up by a large group does not hide a broken one", () => {
  const r = run(week({ own: { new: [600, 597], old: [2400, 2100] }, ...broken }));
  assert.ok(r.total.new > r.total.old);
  assert.equal(r.verdict, "stop");
});

test("a total pulled down only by the mix of shops is not a stop", () => {
  const hard = { forgetful: { new: [400, 272], old: [400, 272] } };
  const r = run(week(hard));
  assert.ok(r.total.new < r.total.old - 0.02, `${r.total.new} ${r.total.old}`);
  assert.notEqual(r.verdict, "stop");
  assert.equal(word(r, "forgetful"), "fine");
});

test("a shop that changed groups during the week stays in the group filed before", () => {
  const w = week(broken);
  const plain = run(w);
  for (const e of w.events) if (w.filed.shops[e.shop][0] === "shared" && e.time >= DAYS[3]) e.group = "own";
  assert.deepEqual(run(w).groups, plain.groups);
});

test("events that came twice change nothing", () => {
  const w = week(broken);
  assert.deepEqual(run({ ...w, events: [...w.events, ...w.events] }), run(w));
});

test("a device clock that is an hour off changes nothing", () => {
  const w = week(broken);
  const off = w.events.map((e) => e.name === "started" ? { ...e, time: new Date(Date.parse(e.time) + 3600e3).toISOString() } : e);
  assert.deepEqual(run({ ...w, events: off }), run(w));
});

test("a group that is not in the file is refused", () => {
  const w = week({});
  w.events.push(...tries("s1", "left_handed", "new", DAYS[0], "ok"));
  assert.throws(() => run(w), /not in the file/);
  const w2 = week({});
  w2.filed.shops.s1 = ["left_handed", "new"];
  assert.throws(() => run(w2), /not in the file/);
});

test("the same week gives the same answer twice, whatever order the events arrive in", () => {
  const w = week(broken);
  assert.deepEqual(run({ ...w, events: [...w.events].reverse() }), run(w));
});

test("the people line comes from the record of releases", () => {
  const p = run(week(broken)).people;
  assert.equal(p.stand_in_days_since, 143);
  assert.match(p.line, /Priya owns this service\. Tomas is named as stand-in.*143 days ago/);
  const recent = { ...record, releases: [...record.releases, { date: "2026-12-20", code_finished: "2026-12-18", what: "released", by: "Tomas" }] };
  const r = judge({ ...week(broken), record: recent, choice, next: "all" });
  assert.doesNotMatch(r.people.line, /Priya alongside/);
});

test("the speed figure is days from finished code to the shops, from the record", () => {
  assert.deepEqual([run(week({})).speed.before, run(week({})).speed.now], [9, 3]);
});

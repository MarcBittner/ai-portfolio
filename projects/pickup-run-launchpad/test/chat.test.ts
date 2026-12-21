import { test } from "node:test";
import assert from "node:assert/strict";
import { parseChat } from "../src/chat.js";
import { Store, recap, reminders, eventPage } from "../src/store.js";

const CHAT = `12/5/26, 9:14 AM - Messages and calls are end-to-end encrypted.
12/5/26, 9:15 AM - Dre: Run Sat 9am at Rosemont Park, who's in
12/5/26, 9:16 AM - Dre: im in
12/5/26, 9:17 AM - Kay: I'm out this week
12/5/26, 9:18 AM - Tomas: count me in
12/5/26, 9:19 AM - Tomas: my number 310-555-0142 if you add me to the other chat
12/6/26, 7:00 PM - Kay: sat 9 again?
12/6/26, 7:01 PM - Kay: in
12/6/26, 7:02 PM - Dre added Jo
garbled line with no timestamp`;

test("parses members, slot and court from an exported chat", () => {
  const r = parseChat(CHAT);
  assert.deepEqual(r.members.map((m) => m.name).sort(), ["Dre", "Jo", "Kay", "Tomas"]);
  assert.equal(r.slot?.day, "Saturday");
  assert.equal(r.slot?.hour, 9);
  assert.equal(r.court, "Rosemont Park");
  assert.equal(r.members.find((m) => m.name === "Tomas")?.phone, "3105550142");
  assert.ok(r.skipped >= 2);
});

test("an out reply is not counted as in", () => {
  const kay = parseChat(CHAT).members.find((m) => m.name === "Kay")!;
  assert.equal(kay.outs, 1);
  assert.equal(kay.ins, 1);
  assert.equal(kay.reliability, 0.5);
});

test("non-chat text yields no members", () => {
  assert.equal(parseChat("hello\nworld").members.length, 0);
});

test("hosting from an import prefills the game and the funnel counts distinct users", () => {
  const s = new Store();
  s.track("u1", "signup");
  s.track("u1", "signup");
  const g = s.host("u1", parseChat(CHAT), {});
  assert.equal(g.court, "Rosemont Park");
  assert.equal(g.crew.length, 4);
  const f = s.funnel();
  assert.equal(f[0]!.users, 1);
  assert.equal(f.find((x) => x.step === "game_hosted")!.users, 1);
});

test("recap counts only players who said in and showed", () => {
  const s = new Store();
  const g = s.host("u1", null, { title: "Test", court: "C", day: "Sunday", hour: 10 });
  s.rsvp(g.id, "A", "in");
  s.rsvp(g.id, "B", "in");
  s.rsvp(g.id, "C", "out");
  const done = s.finish(g.id, ["A", "C"])!;
  assert.equal(done.recap!.turnout, 1);
  assert.deepEqual(recap(done).noShows, ["B"]);
});

test("reminder to the unanswered is dropped once 10 are in", () => {
  const s = new Store();
  const g = s.host("u1", null, {});
  for (let i = 0; i < 10; i++) s.rsvp(g.id, `p${i}`, "in");
  assert.equal(reminders(g).length, 2);
});

test("event page escapes names and carries a deep link", () => {
  const s = new Store();
  const g = s.host("u1", null, { title: "<b>x</b>" });
  s.rsvp(g.id, "<script>", "in");
  const html = eventPage(g, "https://x.test");
  assert.ok(!html.includes("<script>"));
  assert.ok(html.includes(`pickuprun://e/${g.id}`));
});

test("funnel never exceeds the top step: rsvps count toward the host", () => {
  const s = new Store();
  s.track("h", "signup");
  const g = s.host("h", null, {});
  s.rsvp(g.id, "A", "in");
  s.rsvp(g.id, "B", "in");
  assert.equal(s.funnel().find((x) => x.step === "rsvp")!.pct, 100);
});

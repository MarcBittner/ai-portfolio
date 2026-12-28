/** What the invented player can do. The player is always the hero of the visitor's sport, never an id from the request. */
import { meOf, type Film, type MeX } from "../me";
import { HERO, MY_AGENCY } from "../priv";
import { athleteCard } from "../queries";
import { log, read, write, type Claim, type Me } from "../store";
import type { Ctx } from "../ui";
import { Refused, text, type Input, type Op } from "./index";

async function change(c: Ctx, fn: (m: MeX, name: string, id: string) => string | void) {
  const id = HERO[c.sport];
  const [a, all] = await Promise.all([athleteCard(c.vid, c.day, id), read("me")]);
  if (!a) return {};
  const m = meOf(all[id], a), name = `${a.first} ${a.last}`;
  const note = fn(m, name, id);
  await write(c, "me", { ...all, [id]: m as Me });
  if (note) await log(c, name, "me", note, id);
  return {};
}
async function answer(c: Ctx, patch: (old: Claim) => Claim, note: (name: string, x: Claim) => string) {
  const id = HERO[c.sport];
  const [a, claims] = await Promise.all([athleteCard(c.vid, c.day, id), read("claims")]);
  if (!a) return {};
  const next = patch(claims[id] ?? { agency: MY_AGENCY, agencyDay: 1 });
  await write(c, "claims", { ...claims, [id]: next });
  await log(c, `${a.first} ${a.last}`, "agent", note(`${a.first} ${a.last}`, next), id);
  return {};
}
const clip = (i: Input, m: MeX): Film => {
  const f = m.film[Number(i.i)];
  if (!f) throw new Refused("That clip is not on your page any more.");
  return f;
};

export const player: Record<string, Op> = {
  "me.claim": (c) => change(c, (m) => { m.claimed = true; m.claimedDay = c.day; }),
  "me.soon": (c, i) => change(c, (m) => { m.enteringSoon = i.on === true && !m.entered; }),
  "me.enter": (c) => change(c, (m, name) => {
    if (m.entered) return;
    m.entered = true; m.enteredDay = c.day; m.enteringSoon = false;
    return `${name} told his school in writing that he will enter the portal.`;
  }),
  "me.film.shown": (c, i) => change(c, (m) => { clip(i, m).shown = i.shown === true; }),
  "me.film.up": (c, i) => change(c, (m) => {
    const n = Number(i.i), f = clip(i, m);
    if (n > 0) { m.film[n] = m.film[n - 1]; m.film[n - 1] = f; }
  }),
  "me.film.add": (c, i) => change(c, (m) => {
    const title = text(i.title, 60), url = text(i.url, 200);
    if (!title) throw new Refused("Give the clip a title.");
    if (!/^https?:\/\/[^\s]+\.[^\s]+$/.test(url)) throw new Refused("Paste the whole link, starting with https://");
    if (m.film.length >= 8) throw new Refused("Eight clips is the most a page shows.");
    m.film.push({ title, url, season: "2026", shown: true });
  }),
  "me.story": (c, i) => change(c, (m) => { m.story = { why: text(i.why, 500), looking: text(i.looking, 500), coach: text(i.coach, 500) }; }),
  "me.classes": (c, i) => change(c, (m) => { if (i.who === "me" || i.who === "asked" || i.who === "programs") m.academics = i.who; }),
  "me.request": (c, i) => change(c, (m) => { m.askAnswer = i.answer === "yes" ? "yes" : i.answer === "no" ? "no" : undefined; m.askDay = c.day; }),
  "me.agent": (c, i) => {
    const other = text(i.other, 60);
    if (i.answer === "two") {
      if (!other) throw new Refused("Write the name of the other agency.");
      return answer(c, (x) => ({ ...x, disputedBy: other, answer: undefined, playerDay: undefined }), (n) => `${n} says ${other} also claims to represent him.`);
    }
    if (i.answer === "other") return answer(c, (x) => ({ ...x, agency: x.disputedBy ?? x.agency, disputedBy: x.agency, answer: "confirmed", playerDay: c.day }), (n, x) => `${n} says ${x.agency} represents him.`);
    if (i.answer === "yes") return answer(c, (x) => ({ ...x, answer: "confirmed", playerDay: c.day }), (n, x) => `${n} confirmed that ${x.agency} represents him.`);
    return answer(c, (x) => ({ ...x, answer: "refused", playerDay: c.day }), (n, x) => `${n} says ${x.agency} does not represent him.`);
  },
};

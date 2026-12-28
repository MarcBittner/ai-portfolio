/** The agency's invented side: who its clients are, who confirmed each link, and the threads with programs. */
import { day as dateText } from "@/components/kit/fact";
import { dayDate, SCHOOLS } from "./domain";
import { GM_SCHOOL, HERO, MY_AGENCY } from "./priv";
import { cardsByIds, memberIds, type AthleteCard } from "./queries";
import { read, type Claim, type Thread } from "./store";
import { sampleSport, type Ctx } from "./ui";

export const PROGRAM = SCHOOLS.find((s) => s.id === GM_SCHOOL)!.name;
export const AGENT_PERSON = "Dana Whitlow";
export const COACH_PERSON = "Coach Ray Alvarez";
export const CLOSED = "He has not entered. Other programs may write from the day his name is posted.";
export const STALE_DAYS = 90;
export const CLASS_WORD: Record<string, string> = { FR: "Freshman", SO: "Sophomore", JR: "Junior", SR: "Senior", GR: "Graduate" };
/** Replies the other side sends at once. They are invented, and the screen says so. */
export const REPLY = {
  agency: "Thank you. I will ask him and come back to you by tomorrow.",
  coach: "Thanks. I will take it to the staff and answer by tomorrow.",
  player: "Thanks for writing. I will answer by tomorrow.",
};

export const isSample = (text: string) => Object.values(REPLY).includes(text);

/** A conversation the program has not begun yet: with whoever speaks for him, or with the player himself. */
export const newThread = (a: AthleteCard, claim: Claim | undefined): Thread => {
  const speaks = claim && claim.answer !== "refused" && !claim.disputedBy ? claim.agency : a.agent;
  return { id: `th-${a.id}`, athleteId: a.id, subject: `About ${fullName(a)}`, between: [PROGRAM, speaks ?? fullName(a)], messages: [] };
};

/** A question from the other side that still needs an answer. Their short sample reply asks nothing. */
export const waitsFor = (t: Thread | undefined, side: "coach" | "agency") => {
  const l = t?.messages.at(-1);
  return !!l && l.from !== side && !isSample(l.text);
};

export const on = (d: number) => dateText(dayDate(d));
export const fullName = (a: AthleteCard) => `${a.first} ${a.last}`;
export const school = (a: AthleteCard) => a.cur_name ?? a.origin_name ?? a.juco_school ?? "No school on record";

const hash = (s: string) => { let h = 2166136261; for (const ch of s) h = Math.imul(h ^ ch.charCodeAt(0), 16777619); return h >>> 0; };
const shuffled = (ids: string[]) => [...ids].sort((a, b) => hash(a) - hash(b) || a.localeCompare(b));

export interface Roster { claims: Record<string, Claim>; entered: string | undefined; contested: string | undefined; quiet: string | undefined }

/** The list a new visitor finds. Read from the first day of the season, so it stays the same as days go by. */
async function starting(c: Ctx): Promise<Roster> {
  const sport = sampleSport(c.sport);
  const pool = await cardsByIds(1, await memberIds(c.vid, 1, { sport, agent: "yes" }));
  pool.sort((a, b) => a.id.localeCompare(b.id));
  const inPortal = (a: AthleteCard) => a.status !== "rostered";
  let own = pool.filter((a) => a.agent === MY_AGENCY && a.cur_name !== PROGRAM);
  if (own.length < 5) {
    const free = await cardsByIds(1, shuffled(await memberIds(c.vid, 1, { sport, agent: "no" })).slice(0, 80));
    const fit = shuffled(free.filter((a) => !!a.origin_name && a.cur_name !== PROGRAM && a.origin_name !== PROGRAM).map((a) => a.id)).map((id) => free.find((a) => a.id === id)!);
    const have = own.filter(inPortal).length;
    own = [...own, ...fit.filter(inPortal).slice(0, Math.max(0, 2 - have)), ...fit.filter((a) => !inPortal(a))].slice(0, 6);
  }
  own.sort((a, b) => Number(inPortal(b)) - Number(inPortal(a)) || a.id.localeCompare(b.id));
  const contested = pool.find((a) => a.agent !== MY_AGENCY && inPortal(a) && a.cur_name !== PROGRAM && a.origin_name !== PROGRAM);

  const claims: Record<string, Claim> = {};
  const all = (d: number): Claim => ({ agency: MY_AGENCY, agencyDay: d - 2, playerDay: d, programDay: d + 3 });
  own.forEach((a, i) => {
    claims[a.id] = i === 1 ? { agency: MY_AGENCY, agencyDay: -20, playerDay: -18, answer: "confirmed" }
      : i === 2 ? { ...all(-118), answer: "confirmed" }
      : i === 3 ? { agency: MY_AGENCY, agencyDay: -5 }
      : { ...all(-30 - i * 4), answer: "confirmed" };
  });
  if (contested) claims[contested.id] = { agency: MY_AGENCY, agencyDay: -9, disputedBy: contested.agent ?? "Another agency" };
  claims[c.sport === "basketball" ? "a0128" : "a0121"] = { agency: MY_AGENCY, agencyDay: 1 };
  return { claims, entered: own.find(inPortal)?.id, contested: contested?.id, quiet: own.find((a) => !inPortal(a))?.id };
}

/** An invented client answers the day after he was asked. The player of the story is left out: the visitor answers for him. */
function answered(id: string, cl: Claim, today: number, known: boolean): Claim {
  const asked = cl.agencyDay ?? 0;
  if (id === HERO.football || id === HERO.basketball || asked < 1 || asked >= today || (cl.playerDay ?? -999) >= asked) return cl;
  // A new claim on another agency's client gets a no as often as a yes.
  const no = !known && cl.disputedBy != null && hash(id) % 2 === 1;
  return { ...cl, playerDay: asked + 1, answer: no ? "refused" : "confirmed" };
}
/** Starting claims with everything done since (by the agency here, by the player in his portal) on top. */
export async function roster(c: Ctx): Promise<Roster> {
  const [seed, stored] = await Promise.all([starting(c), read("claims")]);
  const claims = Object.fromEntries(Object.entries({ ...seed.claims, ...stored }).map(([id, cl]) => [id, answered(id, cl, c.day, id in seed.claims)]));
  return { ...seed, claims };
}

export const isOurs = (cl: Claim | undefined) => !!cl && (cl.agency === MY_AGENCY || cl.disputedBy === MY_AGENCY);

/** The same link from this agency's side: when he chose the other one, the answer to us was no. */
export const forUs = (cl: Claim): Claim => cl.agency !== MY_AGENCY && cl.disputedBy === MY_AGENCY && cl.answer === "confirmed" ? { ...cl, agency: MY_AGENCY, disputedBy: cl.agency, answer: "refused" } : cl;

export type LinkState = "disputed" | "refused" | "waiting" | "stale" | "player" | "all";
export function linkState(cl: Claim, today: number): LinkState {
  if (cl.answer === "refused") return "refused";
  if (cl.disputedBy && !cl.answer) return "disputed";
  if (!cl.playerDay) return "waiting";
  if (today - cl.playerDay > STALE_DAYS) return "stale";
  if ((cl.programDay ?? 999) < cl.playerDay) return "player";
  return cl.programDay ? "all" : "player";
}
export const STATE_TEXT: Record<LinkState, string> = { disputed: "Disputed", refused: "He says no", waiting: "Waiting for the player", stale: "Old confirmation", player: "Confirmed by the player", all: "Confirmed by all" };
export const confirmed = (s: LinkState) => s === "all" || s === "player" || s === "stale";

export const enteredPortal = (a: AthleteCard, me?: { entered?: boolean }) => a.status !== "rostered" || !!me?.entered;

/** Threads a new visitor finds, with what has been written since on top. Only players of the present sport. */
export async function threads(c: Ctx): Promise<{ items: Thread[]; cards: Map<string, AthleteCard> }> {
  const [r, stored] = await Promise.all([starting(c), read("threads")]);
  const between = [PROGRAM, MY_AGENCY];
  const seed: Thread[] = [];
  if (r.entered) seed.push({ id: `th-${r.entered}`, athleteId: r.entered, subject: "A visit next week", between, messages: [
    { from: "coach", day: 1, text: "We saw that his school posted his name. Is he open to a visit next week?" },
  ] });
  if (r.contested) seed.push({ id: `th-${r.contested}`, athleteId: r.contested, subject: "Who speaks for him", between, messages: [
    { from: "coach", day: 1, text: "Two agencies list him. Who speaks for him?" },
    { from: "agency", day: 1, text: "We will ask him to settle it. His answer decides, and you will see it on his page." },
  ] });
  if (r.quiet) seed.push({ id: `th-${r.quiet}`, athleteId: r.quiet, subject: "Not open for messages", between, messages: [] });
  const byId = new Map(stored.items.map((t) => [t.id, t]));
  const items = [...seed.map((t) => byId.get(t.id) ?? t), ...stored.items.filter((t) => !seed.some((s) => s.id === t.id))];
  const list = await cardsByIds(c.day, [...new Set(items.map((t) => t.athleteId).filter((x): x is string => !!x))]);
  const cards = new Map(list.map((a) => [a.id, a]));
  return { items: items.filter((t) => t.athleteId && cards.get(t.athleteId)?.sport === sampleSport(c.sport)), cards };
}

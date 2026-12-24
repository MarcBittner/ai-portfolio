export const SKILLS = ["systems", "support", "security", "data"] as const;
export type Skill = (typeof SKILLS)[number];
export type Kind = "build" | "buy" | "stop" | "wait" | "keep";
export const MONTHS = [1, 2, 3, 4, 5, 6];

export interface Option { kind: Kind; effort: Partial<Record<Skill, number>>; months: number; once: number; monthly: number; hours_back: number; upkeep: Partial<Record<Skill, number>>; health_data: boolean }
export interface Today { upkeep: Option["upkeep"]; monthly: number; hours_back: number }
export interface Item { today?: Today; id: string; title: string; asked_by: string; due: number | null; agreement: number | null; needs: string; options: Option[] }
export interface Person { name: string; skill: Skill; hours: number; leaves_after: number | null }
export interface Inputs {
  people: Person[]; load: Partial<Record<Skill, { base: number; per_hire: number; per_head: number }>>;
  headcount: number; hires: number; budget: number; staff_rate: number; it_rate: number;
  contractor: boolean; contractor_rate: number; contractor_hours: number; items: Item[];
}
export interface Choice { id: string; title: string; asked_by: string; due: number | null; running: boolean; kind: Kind; start: number | null; live: number | null; hours_gained: number; value: number; spend: number; reason: string }
export interface Plan {
  fits: boolean; proven_best: boolean; impossible: string[]; shortages: { skill: Skill; month: number; hours: number }[]; money_short: number;
  value: number; spend: number; contractor_cost: number; hours_back_at_end: number;
  months: { skill: Skill; month: number; room: number; used: number; contractor: number }[]; choices: Choice[];
}
export interface Way { proven_best: boolean; kind: Kind; current: boolean; blocked: string; difference: number; live: number | null; changes: { title: string; was: string; now: string }[] }

export const WORD: Record<Kind, string> = { build: "Build", buy: "Buy", stop: "Stop", wait: "Not now", keep: "Keep" };
export const money = (n: number) => `${n < 0 ? "−" : ""}$${Math.abs(Math.round(n)).toLocaleString("en-US")}`;
export const signed = (n: number) => `${n > 0 ? "+" : ""}${money(n)}`;
export const hours = (n: number) => (Math.round(n) || 0).toLocaleString("en-US").replace("-", "−");

export const says = (c: Pick<Choice, "kind" | "live">) =>
  c.kind === "wait" ? "not now" : c.kind === "keep" ? "keep as it is" : c.kind === "stop" ? `stop, gone in month ${c.live}` : `${c.kind}, live in month ${c.live}`;

/** "Build 3, buy 5, stop 2, not now 2": the sentence a leader repeats in the meeting. */
export function verdict(p: Plan): string {
  const parts = (["build", "buy", "stop", "wait", "keep"] as Kind[])
    .map((k) => [k, p.choices.filter((c) => c.kind === k).length] as const).filter(([, n]) => n)
    .map(([k, n]) => `${WORD[k].toLowerCase()} ${n}`);
  const text = parts.join(", ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

const perSkill = (h: Partial<Record<Skill, number>>, wanted: (n: number) => boolean) =>
  SKILLS.filter((s) => wanted(h[s] ?? 0)).map((s) => `${hours(Math.abs(h[s]!))} ${s}`).join(", ");

/** What goes into one option, as entered in the list, so that a reader can redo the sum. */
export function basis(i: Item, o: Option): string[] {
  const work = perSkill(o.effort, (n) => n > 0);
  const upkeep = perSkill(o.upkeep, (n) => n > 0);
  const relief = perSkill(o.upkeep, (n) => n < 0);
  const price = [o.once ? `${money(o.once)} once` : "", o.monthly ? `${money(o.monthly)} a month` : ""].filter(Boolean).join(", ");
  return [
    work ? `Work: ${work} hours over ${o.months} ${o.months === 1 ? "month" : "months"}.` : "",
    price ? `Price: ${price}.` : "No price.",
    upkeep ? `IT upkeep after that: ${upkeep} hours a month.` : "",
    relief ? `Takes ${relief} hours a month off daily work.` : "",
    o.hours_back ? `Gives staff ${hours(o.hours_back)} hours a month.` : "",
    needsAgreement(i) ? (o.health_data ? "The vendor gets health records." : "No vendor gets health records.") : "",
  ].filter(Boolean);
}

/** What something costs as it runs today. */
export function todayBasis(t: Today | undefined): string {
  const upkeep = perSkill(t?.upkeep ?? {}, (n) => n > 0);
  const parts = [t?.monthly ? `${money(t.monthly)} a month` : "", upkeep ? `${upkeep} hours of IT upkeep a month` : ""].filter(Boolean);
  return parts.length ? `Today: ${parts.join(", ")}.${t?.hours_back ? ` It gives staff ${hours(t.hours_back)} hours a month.` : ""}` : "";
}

/** What a changed fact did to the plan. Moves in time alone are counted, not listed. */
export function difference(before: Plan, after: Plan) {
  const old = new Map(before.choices.map((c) => [c.id, c]));
  const both = after.choices.flatMap((c) => { const o = old.get(c.id); return o ? [[o, c] as const] : []; });
  return {
    otherList: both.length !== before.choices.length || both.length !== after.choices.length,
    value: after.value - before.value,
    moved: both.filter(([a, b]) => a.kind !== b.kind).map(([a, b]) => ({ title: b.title, was: says(a), now: says(b) })),
    shifted: both.filter(([a, b]) => a.kind === b.kind && a.live !== b.live).length,
  };
}

/** Two states of one request in the fewest words: "live in month 5 → 7" when only the date moves. */
export function move(was: string, now: string): string {
  const [a, b] = [was, now].map((t) => /^(.*month )(\d+)$/.exec(t));
  return a && b && a[1] === b[1] ? `${was} → ${b[2]}` : `${was} → ${now}`;
}

const NOTICE: Record<Skill, string> = {
  systems: "The only systems person gives notice", support: "The only support person gives notice",
  security: "The only security person gives notice", data: "The only data person gives notice",
};

/** The changes a head of IT hears about on a Monday, made from the list in use. Each is left out once it is true. */
export function news(i: Inputs): { label: string; what: string; part: Partial<Inputs> }[] {
  const out = [];
  const unsigned = i.items.find((x) => needsAgreement(x) && x.agreement === null);
  if (unsigned) out.push({
    label: "A vendor signs its health-data agreement", what: `${unsigned.title}: agreement in force from month 2`,
    part: { items: i.items.map((x) => (x === unsigned ? { ...x, agreement: 2 } : x)) },
  });
  const staying = i.people.filter((p) => p.leaves_after === null);
  const only = staying.find((p) => staying.filter((q) => q.skill === p.skill).length === 1);
  if (only && staying.length === i.people.length) out.push({
    label: NOTICE[only.skill], what: `The only ${only.skill} person leaves after month 1`,
    part: { people: i.people.map((p) => (p === only ? { ...p, leaves_after: 1 } : p)) },
  });
  if (i.hires > 0 && i.hires <= 250) out.push({ label: `The company hires ${i.hires * 2} people a month, not ${i.hires}`, what: `${i.hires * 2} new hires a month`, part: { hires: i.hires * 2 } });
  return out;
}

/** Shortages of one skill as one phrase: "security 11 to 110 hours in months 1 to 6". */
export function shortText(p: Plan): string {
  return SKILLS.flatMap((skill) => {
    const s = p.shortages.filter((x) => x.skill === skill);
    if (!s.length) return [];
    const [lo, hi] = [Math.min(...s.map((x) => x.hours)), Math.max(...s.map((x) => x.hours))];
    const months = s.map((x) => x.month);
    const say = (n: number) => (n < 0.5 ? "under 1" : hours(n));
    const size = say(lo) === say(hi) ? say(lo) : `${say(lo)} to ${say(hi)}`;
    return [`${size} ${skill} ${size === "1" || size === "under 1" ? "hour" : "hours"} in ${months.length === 1 ? `month ${months[0]}` : `months ${months.length > 2 && months.at(-1)! - months[0] === months.length - 1 ? `${months[0]} to ${months.at(-1)}` : months.join(", ")}`}`];
  }).join("; ");
}

export const byKind = (p: Plan) => {
  const order: Kind[] = ["build", "buy", "stop", "keep", "wait"];
  return [...p.choices].sort((a, b) => Number(!a.due) - Number(!b.due) || order.indexOf(a.kind) - order.indexOf(b.kind) || b.value - a.value);
};

export const needsAgreement = (i: Item) => i.options.some((o) => o.health_data);

const KEY = "build-buy-stop/1";
export function load(store: Pick<Storage, "getItem">): Inputs | null {
  try {
    const s = JSON.parse(store.getItem(KEY) ?? "null") as Inputs | null;
    return s && Array.isArray(s.people) && Array.isArray(s.items) && s.items.every((i) => Array.isArray(i.options)) && s.load ? s : null;
  } catch {
    return null;
  }
}
export function save(store: Pick<Storage, "setItem" | "removeItem">, i: Inputs | null) {
  try {
    if (i) store.setItem(KEY, JSON.stringify(i)); else store.removeItem(KEY);
  } catch { /* storage is blocked or full: the page works, but a reload starts with the sample */ }
}

const cell = (v: string | number) => (/[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v));
/** The table as it stands now, so an agreement changed on the page is in it. */
export function toCsv(items: Item[]): string {
  const head = ["request", "asked by", "due month", "needs", "agreement month", "option", "work months", "once", "per month", "hours back", "health data", ...SKILLS, ...SKILLS.map((s) => `upkeep ${s}`)];
  const rows = items.flatMap((i) => {
    const first = [i.title, i.asked_by, i.due ?? "", i.needs, i.agreement ?? ""];
    const t = i.today;
    const running = t && (t.monthly || t.hours_back || SKILLS.some((s) => t.upkeep[s]));
    return [
      ...(running ? [[...first, "today", "", "", t.monthly, t.hours_back, "", "", "", "", "", ...SKILLS.map((s) => t.upkeep[s] ?? 0)]] : []),
      ...i.options.map((o) => [...first, o.kind, o.months, o.once, o.monthly, o.hours_back, o.health_data ? "yes" : "no", ...SKILLS.map((s) => o.effort[s] ?? 0), ...SKILLS.map((s) => o.upkeep[s] ?? 0)]),
    ];
  });
  return [head, ...rows].map((r) => r.map(cell).join(",")).join("\n");
}

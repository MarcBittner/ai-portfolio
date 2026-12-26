import { DAYTIME, NIGHT, NOT_NAMES, OPENERS, PRONOUN, RELATIVE, ROLES, TEAM, WORD_NAMES } from "./words.js";

export type Shift = "day" | "night";
export type Caregiver = { id: string; name: string; goesBy: string; role: string; shifts: { visit: string; shift: Shift }[] };
export type Visit = { id: string; unit: string; patient: string; room: string; from: string; to: string };

export type Found = {
  ids: string[]; // people the text supports
  open: string[]; // people it could be, when it is not clear
  why: string;
  clear: boolean;
  team: boolean;
};

/** Edit distance of at most one, with two swapped letters counted as one mistake. */
function nearly(a: string, b: string): boolean {
  if (a === b) return true;
  if (Math.min(a.length, b.length) < 5 || Math.abs(a.length - b.length) > 1) return false;
  let i = 0;
  while (i < a.length && a[i] === b[i]) i++;
  const [x, y] = [a.slice(i), b.slice(i)];
  return x.slice(1) === y.slice(1) || x === y.slice(1) || x.slice(1) === y || (x[0] === y[1] && x[1] === y[0] && x.slice(2) === y.slice(2));
}

const plain = (s: string) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
const namesOf = (c: Caregiver) => [...c.name.split(/\s+/), ...c.goesBy.split(/[\s,]+/)].filter((n) => n.length > 1).map(plain);

const list = (names: string[]) => (names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} and ${names.at(-1)}`);

function here(c: Caregiver, visit: string): boolean {
  return c.shifts.some((s) => s.visit === visit);
}

/** Who a piece of text is about, from the text and the roster alone. `before` is who the sentence before was clearly about. */
export function findPeople(text: string, visit: Visit, people: Caregiver[], before: string[] | null): Found {
  const patient = new Set(plain(visit.patient).split(/\s+/));
  const nameOf = (id: string) => people.find((c) => c.id === id)!.name;
  const words = [...text.matchAll(/\p{L}[\p{L}'’-]*/gu)].map((m) => ({ raw: m[0].replace(/['’]s$/, ""), at: m.index, end: m.index + m[0].length }));
  const shift: Shift | null = NIGHT.test(text) === DAYTIME.test(text) ? null : NIGHT.test(text) ? "night" : "day";

  type Mention = { raw: string; ids: string[]; end: number; guess: boolean };
  const mentions: Mention[] = [];
  const strangers: string[] = [];
  const maybe: string[] = []; // a capital word that opens a sentence: a name, or only a word
  words.forEach((w, i) => {
    const low = plain(w.raw);
    const capital = /^\p{Lu}\p{Ll}/u.test(w.raw);
    let ids = !capital && (low.length < 4 || WORD_NAMES.has(low)) ? [] : people.filter((c) => namesOf(c).includes(low)).map((c) => c.id);
    const exact = ids.length > 0;
    if (!exact && capital && !patient.has(low) && !NOT_NAMES.has(w.raw)) {
      ids = people.filter((c) => namesOf(c).some((n) => nearly(n, low))).map((c) => c.id);
    }
    if (ids.length) {
      const last = mentions.at(-1);
      const both = last && /^\s+$/.test(text.slice(last.end, w.at)) ? last.ids.filter((x) => ids.includes(x)) : [];
      if (last && both.length) Object.assign(last, { raw: `${last.raw} ${w.raw}`, ids: both, end: w.end, guess: last.guess || !exact });
      else mentions.push({ raw: w.raw, ids, end: w.end, guess: !exact });
    } else if (capital && !patient.has(low) && !NOT_NAMES.has(w.raw)) {
      const title = i > 0 && /^(nurse|dr|doctor)$/i.test(words[i - 1].raw);
      const pair = /^\s+(and|&)\s+\p{Lu}/u.test(text.slice(w.end)) || /\p{Lu}\p{Ll}+,?\s+(and|&)\s+$/u.test(text.slice(0, w.at));
      const middle = i > 0 && !/[.!?\n"“]\s*$/.test(text.slice(0, w.at));
      if (title || pair || middle) strangers.push(w.raw);
      else if (!OPENERS.has(w.raw) && !/['’]/.test(w.raw)) maybe.push(w.raw);
    }
  });

  const no = (why: string, open: string[] = []): Found => ({ ids: [], open, why, clear: false, team: false });

  if (mentions.length) {
    const ids = new Set<string>();
    const read: string[] = [];
    for (const m of mentions) {
      let on = m.ids.filter((x) => here(people.find((c) => c.id === x)!, visit.id));
      if (!on.length) return no(`${nameOf(m.ids[0])} did not work on ${visit.unit} during this stay.`);
      if (on.length > 1 && shift) {
        const fit = on.filter((x) => people.find((c) => c.id === x)!.shifts.some((s) => s.visit === visit.id && s.shift === shift));
        if (fit.length) on = fit;
      }
      if (on.length > 1) {
        const role = ROLES.find(([, rx]) => rx.test(text))?.[0];
        const fit = on.filter((x) => people.find((c) => c.id === x)!.role === role);
        if (fit.length) on = fit;
      }
      if (on.length > 1) return no(`"${m.raw}" fits ${on.length} people who worked this stay: ${list(on.map(nameOf))}.`, on);
      ids.add(on[0]);
      if (m.guess) read.push(`"${m.raw}" is read as ${nameOf(on[0])}.`);
    }
    if (strangers.length) return no(`It also names ${list([...new Set(strangers)])}, and nobody on the roster has that name.`, [...ids]);
    const all = [...ids];
    return { ids: all, open: [], why: [...read, `The text names ${list(all.map(nameOf))}, on shift during this stay.`].join(" "), clear: true, team: false };
  }
  if (strangers.length) return no(`Nobody on the roster is called ${list([...new Set(strangers)])}.`);
  if (maybe.length) return no(`"${maybe[0]}" may be a name, and nobody on the roster has it.`);

  const role = ROLES.find(([, rx]) => rx.test(text))?.[0];
  if (role) {
    const fit = people.filter((c) => c.role === role && here(c, visit.id)
      && (!shift || c.shifts.some((s) => s.visit === visit.id && s.shift === shift)));
    if (fit.length === 1) {
      return { ids: [fit[0].id], open: [], why: `${fit[0].name} is the only ${role.toLowerCase()} it can be on this roster.`, clear: true, team: false };
    }
    if (fit.length) return no(`It says ${role.toLowerCase()}, and that fits ${fit.length} people.`, fit.map((c) => c.id));
    return no(`No ${role.toLowerCase()} is on the roster for this stay.`);
  }
  if (TEAM.test(text)) return { ids: [], open: [], why: `It thanks the whole team of ${visit.unit}.`, clear: true, team: true };
  if (PRONOUN.test(text)) {
    const other = RELATIVE.exec(text);
    if (other && other.index < PRONOUN.exec(text)!.index) return no(`It speaks of "${other[0]}" first, so it is not clear who is thanked.`, before ?? []);
    if (before?.length === 1) return { ids: before, open: [], why: `No name here. The sentence before is about ${nameOf(before[0])}.`, clear: true, team: false };
    return no("It says she, he or they, and it is not clear who that is.", before ?? []);
  }
  return no("It names nobody.");
}

export { list };

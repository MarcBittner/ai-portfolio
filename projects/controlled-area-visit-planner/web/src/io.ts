import { CLOSE, DAYS, OPEN, at, byDoors, checkItem, checkVisit, fixesForItem, fixesForVisit, inText, list, routeOf, span, when } from "./engine";
import type { Failed, Finding, Way, World } from "./engine";

export type Verdict = "go" | "change" | "no";
export interface Row { id: string; what: "visit" | "item"; name: string; time: string; from: number; to: number; found: Finding[]; ways: Way[]; failed: Failed[]; verdict: Verdict }
export function review(w: World): Row[] {
  const row = (what: Row["what"], x: { id: string; name: string; from: number; to: number }, found: Finding[], f: { ways: Way[]; failed: Failed[] }): Row =>
    ({ id: x.id, what, name: x.name, from: x.from, to: x.to, time: span(x.from, x.to), found, ...f, verdict: !found.length ? "go" : f.ways.length ? "change" : "no" });
  return [...w.visits.map((v) => row("visit", v, checkVisit(w, v), fixesForVisit(w, v))), ...w.items.map((i) => row("item", i, checkItem(w, i), fixesForItem(w, i)))].sort((a, b) => a.from - b.from);
}
export const VERDICT: Record<Row["what"], Record<Verdict, string>> = {
  visit: { go: "Go ahead", change: "Change first", no: "Do not let in" }, item: { go: "Room is closed", change: "Room is not closed", no: "Do not deliver" },
};
export const hours = (n: number) => n < 1 ? `${Math.round(n * 60)} minutes` : `${Number(n.toFixed(2))} ${n === 1 ? "hour" : "hours"}`;

/** The week as orders for the guards and escorts, hour by hour. */
export function orders(w: World, rows: Row[]): string {
  const jobs: [number, string][] = [];
  for (const g of w.glass) for (const s of g.down) jobs.push([s.from, `Lower the blind at ${g.id} until ${when(s.to)}.`]);
  for (const d of w.doors) for (const s of d.guards) jobs.push([s.from, `Guard at door ${d.id} until ${when(s.to)}.`]);
  for (const i of w.items) { for (const s of i.covered) jobs.push([s.from, `${i.name} stays covered until ${when(s.to)}.`]); }
  for (const r of rows) {
    if (r.verdict !== "go") { jobs.push([r.from, `${r.what === "visit" ? "STOP" : "DO NOT DELIVER"}: ${r.name}. ${r.found[0].text}`]); continue; }
    if (r.what === "item") { const i = w.items.find((x) => x.id === r.id)!; jobs.push([i.from, `${i.name} (${i.law} ${i.category}) comes into ${inText(w, i.room)}.`]); continue; }
    const v = w.visits.find((x) => x.id === r.id)!, name = (id: string) => w.people.find((p) => p.id === id)!.name, route = routeOf(w, v)!;
    jobs.push([v.from, `${v.name}, until ${when(v.to)}: ${list(v.who.map(name))}. ${v.escort ? `${name(v.escort)} escorts.` : "No escort."} From ${inText(w, v.entrance)} by ${byDoors(route.doors)} to ${inText(w, v.dest)}, and the same way back.`]);
  }
  jobs.sort((a, b) => a[0] - b[0]);
  return ["Orders for the week", "", ...(jobs.length ? jobs.map(([t, x]) => `${when(t)}  ${x}`) : ["Nothing is planned."]), "", "Based on the licences and door dates entered. Export counsel has the last word."].join("\n") + "\n";
}

export const LIMITS = { rooms: 40, doors: 60, glass: 40, people: 40, items: 20, licences: 40, visits: 20 };
const LAST = at(7, 0);

/** Reads a plan file, or throws an error that names the entry. */
export function parseWorld(text: string): World {
  if (!text.trim()) throw new Error("The box is empty. Paste a plan file.");
  if (text.length > 500_000) throw new Error("The file is larger than 500 KB.");
  let raw: Record<string, unknown>;
  try { raw = JSON.parse(text); } catch (e) { throw new Error(`This is not a plan file (JSON): ${(e as Error).message.slice(0, 120)}`); }
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) throw new Error('The file must be an object with "rooms", "doors" and so on.');
  type O = Record<string, unknown>;
  const fail = (where: string, what: string): never => { throw new Error(`${where}: ${what}.`); };
  const str = (o: O, k: string, at: string, max = 60) => { const v = o[k]; return typeof v === "string" && v.trim() && v.length <= max ? v.trim() : fail(at, `"${k}" must be a text of 1 to ${max} letters`); };
  const num = (o: O, k: string, at: string, lo: number, hi: number, whole = true) => { const v = o[k]; return typeof v === "number" && v >= lo && v <= hi && (!whole || Number.isInteger(v)) ? v : fail(at, `"${k}" must be a ${whole ? "whole " : ""}number from ${lo} to ${hi}`); };
  const bool = (o: O, k: string, at: string) => (typeof o[k] === "boolean" ? (o[k] as boolean) : fail(at, `"${k}" must be true or false`));
  const one = <T extends string>(o: O, k: string, at: string, of: T[]) => (of.includes(o[k] as T) ? (o[k] as T) : fail(at, `"${k}" must be ${of.join(" or ")}`));
  const texts = (o: O, k: string, at: string, max: number) => { const v = o[k]; return Array.isArray(v) && v.length <= max && v.every((x) => typeof x === "string" && x.trim() && x.length <= 60) ? (v as string[]).map((x) => x.trim()) : fail(at, `"${k}" must be a list of up to ${max} texts`); };
  const time = (o: O, at: string) => { const from = num(o, "from", at, 0, LAST), to = num(o, "to", at, 0, LAST); return to > from ? { from, to } : fail(at, '"to" must be later than "from"'); };
  const spans = (o: O, k: string, at: string) => { const v = o[k] ?? []; return Array.isArray(v) && v.length <= 100 ? v.map((x) => time((x ?? {}) as O, `${at}, ${k}`)) : fail(at, `"${k}" must be a list`); };
  const all = <T extends { id: string }>(k: keyof typeof LIMITS, f: (o: O, at: string, id: string) => T): T[] => {
    const v = raw[k];
    if (!Array.isArray(v)) return fail(k, "this list is missing");
    if (v.length > LIMITS[k]) return fail(k, `the page takes up to ${LIMITS[k]}`);
    const seen = new Set<string>();
    return v.map((o, n) => {
      const at = `${k}, entry ${n + 1}`;
      if (!o || typeof o !== "object") return fail(at, "this is no object");
      const id = str(o as O, "id", at, 30);
      if (seen.has(id)) fail(at, `the id "${id}" is there twice`);
      seen.add(id);
      return f(o as O, `${at} (${id})`, id);
    });
  };
  const rooms = all("rooms", (o, at, id) => ({ id, name: str(o, "name", at), zone: one(o, "zone", at, ["public", "staff", "controlled"]), x: num(o, "x", at, 0, 5000, false), y: num(o, "y", at, 0, 5000, false), w: num(o, "w", at, 1, 5000, false), h: num(o, "h", at, 1, 5000, false) }));
  if (!rooms.length) fail("rooms", "at least one room is needed");
  const has = (l: { id: string }[], id: string, at: string, what: string) => (l.some((x) => x.id === id) ? id : fail(at, `there is no ${what} "${id}"`));
  const room = (o: O, k: string, at: string) => has(rooms, str(o, k, at, 30), at, "room");
  const pair = (o: O, at: string) => { const a = room(o, "a", at), b = room(o, "b", at); return a !== b ? { a, b, x: num(o, "x", at, 0, 5000, false), y: num(o, "y", at, 0, 5000, false) } : fail(at, "both sides are the same room"); };
  const people = all("people", (o, at, id) => ({ id, name: str(o, "name", at), us: bool(o, "us", at), checked: bool(o, "checked", at), countries: texts(o, "countries", at, 8) }));
  return {
    rooms, people,
    doors: all("doors", (o, at, id) => ({ id, ...pair(o, at), liveFrom: o.liveFrom === null ? null : num(o, "liveFrom", at, 0, LAST), before: one(o, "before", at, ["open", "shut"]), guards: spans(o, "guards", at) })),
    glass: all("glass", (o, at, id) => ({ id, ...pair(o, at), blind: bool(o, "blind", at), down: spans(o, "down", at) })),
    items: all("items", (o, at, id) => ({ id, name: str(o, "name", at), law: one(o, "law", at, ["ITAR", "EAR"]), category: str(o, "category", at, 20), room: room(o, "room", at), ...time(o, at), crew: num(o, "crew", at, 0, 200), canCover: bool(o, "canCover", at), covered: spans(o, "covered", at) })),
    licences: all("licences", (o, at, id) => ({ id, law: one(o, "law", at, ["ITAR", "EAR"]), category: str(o, "category", at, 20), countries: texts(o, "countries", at, 60), until: num(o, "until", at, 0, 1e6) })),
    denied: texts(raw, "denied", "denied", 60),
    visits: all("visits", (o, at, id) => {
      const who = [...new Set(texts(o, "who", at, 40))];
      if (!who.length) fail(at, "nobody is on this visit");
      return { id, name: str(o, "name", at, 80), who: who.map((p) => has(people, p, at, "person")), entrance: room(o, "entrance", at), dest: room(o, "dest", at), ...time(o, at), escort: o.escort === null ? null : has(people, str(o, "escort", at, 30), at, "person"), avoid: texts(o, "avoid", at, 40).map((r) => has(rooms, r, at, "room")) };
    }),
  };
}
export const HOURS: number[] = Array.from({ length: DAYS }, (_, d) => Array.from({ length: CLOSE - OPEN + 1 }, (_, h) => at(d, OPEN + h))).flat();

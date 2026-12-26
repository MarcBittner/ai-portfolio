export type Zone = "public" | "staff" | "controlled";
export interface Room { id: string; name: string; zone: Zone; x: number; y: number; w: number; h: number }
export interface Span { from: number; to: number }
/** Before `liveFrom` the door is unlocked, so anybody can pass, or shut by the builders. A closed door leaf hides what is behind it; a bare frame is entered as glass. Null: not ready this week. */
export interface Door { id: string; a: string; b: string; liveFrom: number | null; before: "open" | "shut"; guards: Span[]; x: number; y: number }
export interface Glass { id: string; a: string; b: string; blind: boolean; down: Span[]; x: number; y: number }
export interface Person { id: string; name: string; us: boolean; checked: boolean; /** Oldest first: each citizenship ever held, and permanent residence held now. The last one counts for the EAR. */ countries: string[] }
export interface Item { id: string; name: string; law: "ITAR" | "EAR"; category: string; room: string; from: number; to: number; crew: number; canCover: boolean; covered: Span[] }
export interface Licence { id: string; law: "ITAR" | "EAR"; category: string; countries: string[]; until: number }
export interface Visit { id: string; name: string; who: string[]; entrance: string; dest: string; from: number; to: number; escort: string | null; avoid: string[] }
export interface World { rooms: Room[]; doors: Door[]; glass: Glass[]; people: Person[]; items: Item[]; licences: Licence[]; denied: string[]; visits: Visit[] }

export const OPEN = 8, CLOSE = 18, DAYS = 5, MAX_ESCORTED = 5;
export const at = (day: number, hour: number) => day * 24 + hour;
const NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const hh = (t: number) => `${String(t % 24).padStart(2, "0")}:00`;
export const when = (t: number) => `${NAMES[Math.floor(t / 24) % 7]} ${hh(t)}`;
export const span = (from: number, to: number) => (Math.floor(from / 24) === Math.floor(to / 24) ? `${when(from)} to ${hh(to)}` : `${when(from)} to ${when(to)}`);
export const list = (x: string[]) => (x.length < 2 ? x.join("") : `${x.slice(0, -1).join(", ")} and ${x[x.length - 1]}`);

const overlap = (a: Span, b: Span) => a.from < b.to && b.from < a.to;
const covers = (spans: Span[], s: Span) => spans.some((x) => x.from <= s.from && x.to >= s.to);

const names = (l: string[], c: string) => l.some((x) => x.trim().toLowerCase() === c.trim().toLowerCase());

export interface Clear { ok: boolean; why: string; never?: boolean; unchecked?: boolean }
/** May this person see or touch this item at that hour, going by the licences entered? */
export function cleared(w: World, p: Person, item: Item, time: number): Clear {
  if (item.law === "EAR" && item.category === "EAR99") return { ok: true, why: "EAR99, not treated as controlled" };
  if (!p.checked) return { ok: false, unchecked: true, why: "status not checked yet" };
  if (p.us) return { ok: true, why: "U.S. person" };
  if (!p.countries.length) return { ok: false, unchecked: true, why: "no citizenship entered" };
  const count = item.law === "ITAR" ? p.countries : p.countries.slice(-1);
  const denied = count.filter((c) => names(w.denied, c));
  if (denied.length) return { ok: false, never: true, why: `${list(denied)}: policy of denial` };
  const fit = w.licences.filter((l) => l.law === item.law && l.category === item.category);
  if (!fit.length) return { ok: false, why: `no licence for ${item.law} ${item.category}` };
  const live = fit.filter((l) => l.until > time);
  if (!live.length) return { ok: false, why: `${fit[0].id} has run out` };
  const good = live.find((l) => count.every((c) => names(l.countries, c)));
  if (good) return { ok: true, why: `covered by ${good.id}` };
  return { ok: false, why: `${live[0].id} does not name ${list(count.filter((c) => !names(live[0].countries, c)))}` };
}

/** "live": reader works for the whole span. */
export function doorState(d: Door, s: Span): "live" | "open" | "shut" { return d.liveFrom !== null && d.liveFrom <= s.from ? "live" : d.before; }
const openPart = (d: Door, s: Span): Span => ({ from: s.from, to: d.liveFrom === null ? s.to : Math.min(s.to, d.liveFrom) });
const loose = (d: Door, s: Span) => doorState(d, s) === "open" && !covers(d.guards, openPart(d, s));

export interface Route { rooms: string[]; doors: string[] }
function search(w: World, v: Visit, passShut: boolean): Route | null {
  const queue: Route[] = [{ rooms: [v.entrance], doors: [] }], seen = new Set([v.entrance]);
  while (queue.length) {
    const r = queue.shift()!, here = r.rooms[r.rooms.length - 1];
    if (here === v.dest) return r;
    for (const d of w.doors) {
      const next = d.a === here ? d.b : d.b === here ? d.a : null;
      if (!next || seen.has(next) || (v.avoid.includes(next) && next !== v.dest) || (!passShut && doorState(d, v) === "shut")) continue;
      seen.add(next); queue.push({ rooms: [...r.rooms, next], doors: [...r.doors, d.id] });
    }
  }
  return null;
}
/** The way in with the fewest doors that is not shut at that hour. */
export const routeOf = (w: World, v: Visit) => search(w, v, false);

export interface Finding extends Span { kind: "sees" | "reaches" | "escort" | "noroute" | "open" | "zone"; text: string; item?: string; glass?: string; door?: string; room?: string; people?: string[]; never?: boolean }
const roomName = (w: World, id: string) => w.rooms.find((r) => r.id === id)?.name ?? id;
export const byDoors = (ids: string[]) => (ids.length ? `door${ids.length > 1 ? "s" : ""} ${list(ids)}` : "no door");
export const inText = (w: World, id: string) => { const n = roomName(w, id); return `the ${n.charAt(0).toLowerCase()}${n.slice(1)}`; };

export function checkVisit(w: World, v: Visit): Finding[] {
  const out: Finding[] = [], s = { from: v.from, to: v.to };
  const people = v.who.map((id) => w.people.find((p) => p.id === id)).filter((p): p is Person => !!p);
  const route = routeOf(w, v);
  if (!route) return [{ ...s, kind: "noroute", text: `No open way leads from ${inText(w, v.entrance)} to ${inText(w, v.dest)}.` }];
  const items = w.items.filter((i) => overlap(i, s));
  const blocked = (i: Item) => people.map((p) => ({ p, c: cleared(w, p, i, v.to - 1) })).filter((x) => !x.c.ok);
  const listed = (b: ReturnType<typeof blocked>) => list(b.map(({ p, c }) => `${p.name} (${c.why})`));

  const escort = v.escort ? w.people.find((p) => p.id === v.escort) : undefined;
  if (v.escort) {
    const say = (why: string) => out.push({ ...s, kind: "escort", text: why });
    const clash = w.visits.find((o) => o.id !== v.id && o.escort === v.escort && overlap(o, s));
    const guest = w.visits.find((o) => o.id !== v.id && o.who.includes(v.escort!) && overlap(o, s));
    if (!escort || !escort.us || !escort.checked) say(`${escort?.name ?? "The escort"} cannot escort: only a checked U.S. person may.`);
    else if (clash) say(`${escort.name} already escorts "${clash.name}" at that time.`);
    else if (guest) say(`${escort.name} is a guest on "${guest.name}" at that time.`);
    else if (people.length > MAX_ESCORTED) say(`${people.length} visitors are too many for one escort. The house rule is ${MAX_ESCORTED}.`);
  }
  for (const i of items) {
    const b = blocked(i);
    if (!b.length) continue;
    const who = { item: i.id, people: b.map((x) => x.p.id), never: b.some((x) => x.c.never) };
    const seen = { from: Math.max(i.from, s.from), to: Math.min(i.to, s.to) };
    if (!covers(i.covered, seen)) {
      if (route.rooms.includes(i.room)) out.push({ ...seen, ...who, kind: "sees", room: i.room, text: `${i.name} stands uncovered in ${inText(w, i.room)}. Not cleared: ${listed(b)}.` });
      else for (const g of w.glass) {
        const side = g.a === i.room ? g.b : g.b === i.room ? g.a : null;
        if (side && route.rooms.includes(side) && !covers(g.down, seen)) out.push({ ...seen, ...who, kind: "sees", glass: g.id, room: side, text: `From ${inText(w, side)}, ${i.name} is in plain view through glass ${g.id}. Not cleared: ${listed(b)}.` });
      }
    }
    if (escort) continue;
    // Without an escort, each unlocked door leads on; a covered item can still be touched.
    const from = new Map<string, string | undefined>(route.rooms.map((r) => [r, undefined]));
    const queue = [...route.rooms];
    while (queue.length) {
      const here = queue.shift()!;
      for (const d of w.doors) {
        const next = d.a === here ? d.b : d.b === here ? d.a : null;
        if (next && !from.has(next) && loose(d, s)) { from.set(next, d.id); queue.push(next); }
      }
    }
    if (from.has(i.room)) {
      const door = from.get(i.room);
      out.push({ ...seen, ...who, kind: "reaches", door, room: i.room, text: door ? `Nobody escorts them, and door ${door} has no working reader. They can walk up to ${i.name} in ${inText(w, i.room)}. Not cleared: ${listed(b)}.` : `Nobody escorts them in ${inText(w, i.room)}, where ${i.name} stands. Not cleared: ${listed(b)}.` });
    }
  }
  return out;
}

/** Controlled hardware may stand only where every way in from a lower zone is locked, shut or guarded, also the way through other controlled rooms. */
export function checkItem(w: World, i: Item): Finding[] {
  if (i.law === "EAR" && i.category === "EAR99") return [];
  const zone = (id: string) => w.rooms.find((r) => r.id === id)?.zone;
  if (zone(i.room) !== "controlled") return [{ from: i.from, to: i.to, kind: "zone", item: i.id, room: i.room, text: `${i.name} would stand in ${inText(w, i.room)}, which is not a controlled area.` }];
  const until = new Map([[i.room, i.to]]), queue = [i.room], out = new Map<string, Finding>();
  while (queue.length) {
    const here = queue.shift()!, s = { from: i.from, to: until.get(here)! };
    for (const d of w.doors) {
      const next = d.a === here ? d.b : d.b === here ? d.a : null;
      if (!next || !loose(d, s)) continue;
      const p = openPart(d, s);
      if (zone(next) === "controlled") { if (p.to > (until.get(next) ?? 0)) { until.set(next, p.to); queue.push(next); } continue; }
      if (p.to <= (out.get(d.id)?.to ?? 0)) continue;
      const on = here === i.room ? "" : ` From ${inText(w, here)} an unlocked door leads on to ${inText(w, i.room)}.`;
      out.set(d.id, { ...p, kind: "open", item: i.id, door: d.id, room: i.room, text: `Door ${d.id} from ${inText(w, next)} has no working reader ${d.liveFrom === null ? "this week" : `until ${when(d.liveFrom)}`}.${on} ${i.name} would stand behind an unlocked door.` });
    }
  }
  return [...out.values()];
}

export const workHours = (from: number, to: number) => { let n = 0; for (let t = from; t < to; t++) if (t % 24 >= OPEN && t % 24 < CLOSE) n++; return n; };

export interface Step { kind: "blind" | "route" | "cover" | "escort" | "guard" | "time" | "out" | "place" | "hold" | "move"; text: string; hours: number; world: World }
export interface Way { kind: Step["kind"]; text: string; hours: number; steps: number; world: World }
export interface Failed { kind: Step["kind"]; text: string; why: string }

const swap = <T extends { id: string }>(l: T[], id: string, f: (x: T) => T) => l.map((x) => (x.id === id ? f(x) : x));
const uniq = <T,>(x: (T | undefined)[]) => [...new Set(x)].filter((y): y is T => y !== undefined);

/** Each single change that speaks to the findings, tried or not. */
function steps(w: World, v: Visit, found: Finding[], failed: Failed[]): Step[] {
  const out: Step[] = [], s = { from: v.from, to: v.to }, length = v.to - v.from;
  const setVisit = (f: (v: Visit) => Visit) => ({ ...w, visits: swap(w.visits, v.id, f) });
  const sees = found.filter((f) => f.kind === "sees"), panes = uniq(sees.map((f) => f.glass));
  if (panes.length) {
    const none = panes.filter((id) => !w.glass.find((g) => g.id === id)!.blind);
    const text = `Lower the blind at ${list(panes)}, ${span(s.from, s.to)}`;
    if (none.length) failed.push({ kind: "blind", text, why: `${list(none)} has no blind.` });
    else out.push({ kind: "blind", text, hours: panes.length / 4, world: { ...w, glass: w.glass.map((g) => (panes.includes(g.id) ? { ...g, down: [...g.down, s] } : g)) } });
    const from = uniq(sees.map((f) => f.room)).filter((r) => r !== v.dest && r !== v.entrance);
    if (from.length) {
      const next = { ...v, avoid: uniq([...v.avoid, ...from]) }, way = routeOf(w, next);
      if (way) out.push({ kind: "route", text: `Walk them ${way.rooms.length > 2 ? `through ${list(way.rooms.slice(1, -1).map((r) => inText(w, r)))}` : `straight in by door ${way.doors[0]}`} instead of ${list(from.map((r) => inText(w, r)))}`, hours: 0, world: setVisit(() => next) });
      else {
        const wish = search(w, next, true), shut = wish?.doors.map((id) => w.doors.find((d) => d.id === id)!).filter((d) => doorState(d, s) === "shut");
        failed.push({ kind: "route", text: `Keep them out of ${list(from.map((r) => inText(w, r)))}`, why: shut?.length ? `${list(shut.map((d) => `Door ${d.id} is shut ${d.liveFrom === null ? "all week" : `until ${when(d.liveFrom)}`}`))}.` : "There is no other way." });
      }
    }
  }
  const things = uniq(sees.map((f) => f.item)).map((id) => w.items.find((i) => i.id === id)!);
  if (things.length) {
    const text = `Cover ${list(things.map((i) => i.name))}, ${span(s.from, s.to)}`, no = things.filter((i) => !i.canCover);
    if (no.length) failed.push({ kind: "cover", text, why: `${list(no.map((i) => i.name))} cannot be covered.` });
    else out.push({ kind: "cover", text, hours: things.reduce((n, i) => n + i.crew * workHours(Math.max(s.from, i.from), Math.min(s.to, i.to)), 0), world: { ...w, items: w.items.map((i) => (things.includes(i) ? { ...i, covered: [...i.covered, s] } : i)) } });
  }
  if (found.some((f) => f.kind === "escort" || f.kind === "reaches"))
    for (const p of w.people) if (p.us && p.checked && p.id !== v.escort && !v.who.includes(p.id)) out.push({ kind: "escort", text: `${p.name} escorts them the whole time`, hours: length, world: setVisit((x) => ({ ...x, escort: p.id })) });
  const doors = uniq(found.filter((f) => f.kind === "reaches").map((f) => f.door));
  if (doors.length) out.push({ kind: "guard", text: `Post a guard at door ${list(doors)}, ${span(s.from, s.to)}`, hours: doors.length * length, world: { ...w, doors: w.doors.map((d) => (doors.includes(d.id) ? { ...d, guards: [...d.guards, s] } : d)) } });
  const stuck = uniq(found.flatMap((f) => f.people ?? []));
  if (stuck.length && stuck.length < v.who.length) out.push({ kind: "out", text: `Go ahead without ${list(stuck.map((id) => w.people.find((p) => p.id === id)!.name))}`, hours: stuck.length * length, world: setVisit((x) => ({ ...x, who: x.who.filter((id) => !stuck.includes(id)) })) });
  const slots: number[] = [];
  for (let d = 0; d < DAYS; d++) for (let h = OPEN; h + length <= CLOSE; h++) if (at(d, h) !== v.from) slots.push(at(d, h));
  slots.sort((a, b) => Math.abs(a - v.from) - Math.abs(b - v.from) || a - b);
  for (const t of slots) { const world = setVisit((x) => ({ ...x, from: t, to: t + length })); if (passes(w, world, v.id)) { out.push({ kind: "time", text: `Move the visit to ${span(t, t + length)}`, hours: 1, world }); break; } }
  for (const r of w.rooms) if (r.zone === "staff" && r.id !== v.dest && r.w * r.h > 0) out.push({ kind: "place", text: `Hold it in ${inText(w, r.id)}`, hours: 1, world: setVisit((x) => ({ ...x, dest: r.id, avoid: x.avoid.filter((a) => a !== r.id) })) });
  return out;
}

/** A visitor who already sees a thing is not worse off when they see it from elsewhere. */
const mark = (f: Finding) => (f.kind === "sees" || f.kind === "reaches" ? `${f.kind} ${f.item}` : f.text);
/** What is wrong with each visit and each piece of hardware; one plan is asked many times. */
const known = new WeakMap<World, Map<string, string[]>>();
const faults = (w: World) => {
  let m = known.get(w);
  if (!m) known.set(w, (m = new Map([...w.visits.map((v) => [v.id, checkVisit(w, v).map(mark)] as const), ...w.items.map((i) => [i.id, checkItem(w, i).map(mark)] as const)])));
  return m;
};
/** The first visit or delivery that has a fault it did not have before. */
const broken = (before: World, after: World) => { const old = faults(before); return [...faults(after)].find(([id, l]) => l.some((x) => !old.get(id)?.includes(x)))?.[0]; };
/** The target is clean and nothing else in the week has a new fault. */
function passes(before: World, after: World, target: string): boolean {
  const v = after.visits.find((x) => x.id === target), i = after.items.find((x) => x.id === target);
  return !(v ? checkVisit(after, v) : checkItem(after, i!)).length && broken(before, after) === undefined;
}
function complaint(before: World, x: Step, target: string): string {
  const v = x.world.visits.find((y) => y.id === target), i = x.world.items.find((y) => y.id === target);
  const own = v ? checkVisit(x.world, v) : checkItem(x.world, i!);
  if (own.length) return own[0].text;
  const hit = broken(before, x.world);
  const other = x.world.visits.find((y) => y.id === hit)?.name ?? x.world.items.find((y) => y.id === hit)?.name;
  return `It would give "${other}" a new fault.`;
}
const best = (ways: Way[]) => {
  const seen = new Set<string>(), kinds = new Map<string, number>();
  return ways.sort((a, b) => a.hours - b.hours).filter((x) => {
    const key = x.text.split("; ").sort().join(), n = kinds.get(x.kind) ?? 0;
    if (seen.has(key) || n >= 2) return false;
    seen.add(key); kinds.set(x.kind, n + 1); return true;
  }).slice(0, 5);
};

/** Single changes first; two together only when no single one is enough. */
export function fixesForVisit(w: World, v: Visit): { ways: Way[]; failed: Failed[] } {
  const found = checkVisit(w, v), failed: Failed[] = [];
  if (!found.length) return { ways: [], failed };
  const tries = steps(w, v, found, failed), ways: Way[] = [], half: Step[] = [];
  for (const x of tries) if (passes(w, x.world, v.id)) ways.push({ ...x, steps: 1 }); else { half.push(x); if (x.kind !== "place" && x.kind !== "escort") failed.push({ kind: x.kind, text: x.text, why: complaint(w, x, v.id) }); }
  if (!ways.length) for (const a of half) {
    const next = a.world.visits.find((x) => x.id === v.id)!, left = checkVisit(a.world, next);
    if (!left.length) continue;
    for (const b of steps(a.world, next, left, [])) if (b.kind !== a.kind && passes(w, b.world, v.id)) ways.push({ kind: a.kind, text: `${a.text}; ${b.text.charAt(0).toLowerCase()}${b.text.slice(1)}`, hours: a.hours + b.hours, steps: 2, world: b.world });
  }
  return { ways: best(ways), failed };
}

export function fixesForItem(w: World, i: Item): { ways: Way[]; failed: Failed[] } {
  const found = checkItem(w, i), ways: Way[] = [], failed: Failed[] = [], tries: Step[] = [];
  if (!found.length) return { ways, failed };
  const set = (f: (i: Item) => Item) => ({ ...w, items: swap(w.items, i.id, f) });
  const doors = found.filter((f) => f.door);
  if (doors.length) {
    tries.push({ kind: "guard", text: `Post a guard day and night at ${list(doors.map((f) => `door ${f.door}, ${span(f.from, f.to)}`))}`, hours: doors.reduce((n, f) => n + f.to - f.from, 0),
      world: { ...w, doors: w.doors.map((d) => { const f = doors.find((x) => x.door === d.id); return f ? { ...d, guards: [...d.guards, { from: f.from, to: f.to }] } : d; }) } });
    const live = doors.map((f) => w.doors.find((d) => d.id === f.door)!.liveFrom), t = live.includes(null) ? Infinity : Math.max(...(live as number[]));
    if (t < i.to) tries.push({ kind: "hold", text: `Hold the delivery until ${when(t)}, when ${list(doors.map((f) => `door ${f.door}`))} works`, hours: i.crew * workHours(i.from, t), world: set((x) => ({ ...x, from: t })) });
    else failed.push({ kind: "hold", text: "Hold the delivery", why: `The door is not ready before ${i.name} has to leave.` });
  }
  for (const r of w.rooms) if (r.zone === "controlled" && r.id !== i.room) tries.push({ kind: "move", text: `Put it in ${inText(w, r.id)} instead`, hours: i.crew, world: set((x) => ({ ...x, room: r.id })) });
  for (const x of tries) if (passes(w, x.world, i.id)) ways.push({ ...x, steps: 1 }); else failed.push({ kind: x.kind, text: x.text, why: complaint(w, x, i.id) });
  return { ways: best(ways), failed };
}

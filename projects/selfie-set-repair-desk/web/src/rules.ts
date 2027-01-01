// What a set of selfies proves, what it is worth, and the shortest list of photos to ask for when it is not complete.

export type Tray = "recent" | "pose" | "old";
export type Dir = "left" | "right" | "up" | "down";
export const DIRS: Dir[] = ["left", "right", "up", "down"];

export interface Measured {
  width: number; height: number;
  camera: string | null; // local camera time, "2024-05-01T10:00:00"
  faces: number | null; // null: the face model has not seen this photo
  yaw: number; pitch: number; // degrees; yaw > 0 is the person's own left, pitch > 0 is up
  faceShare: number; sharp: number;
  light: number; glare: number; // lightest tenth of the picture, 0 to 255; burnt-out share of the face in percent
  hash: string; // 64 hex digits
}
export interface Photo {
  no: number; tray: Tray; file: string;
  at?: string; // handed in, local time with offset; missing means together with the set
  typed?: string; asked?: Dir; m: Measured;
  out?: boolean; // taken out by the reviewer
  url?: string;
}
export interface PhotoSet { id: string; birth: string; sent: string; lang: string; photos: Photo[] }

export interface Brief {
  recentMin: number; recentMax: number; poseMin: number; poseMax: number; oldMin: number; oldMax: number;
  gapMonths: number; yearsBack: number; minAge: number; turn: number; minSide: number;
  chatCopies: boolean; centsEach: number; bonusPct: number; deadline: string;
}
export const BRIEF: Brief = {
  recentMin: 2, recentMax: 4, poseMin: 2, poseMax: 4, oldMin: 3, oldMax: 16,
  gapMonths: 12, yearsBack: 10, minAge: 18, turn: 15, minSide: 480,
  chatCopies: true, centsEach: 50, bonusPct: 40, deadline: "2026-12-31",
};
// Picture limits. Set on the rendered sample photos, not on a study of real selfies.
export const LIMITS = { sharp: 30, dark: 90, glare: 20, face: 0.2, same: 24 };
const TYPED_SLACK_DAYS = 62; // people remember a month, not a day
const LATE_HOURS = 6; // a selfie from 23:58 may be sent after midnight

export type Code =
  | "out" | "not-measured" | "no-face" | "many-faces" | "small-face" | "small" | "blurred" | "dark" | "bright"
  | "same-picture" | "no-camera-day" | "other-day" | "not-facing" | "small-turn" | "same-turn"
  | "no-date" | "typed-only" | "typed-after-copy" | "copy-refused" | "copy-age" | "print" | "future" | "too-old" | "minor"
  | "today" | "over";
export interface Fault { code: Code; no?: number; n?: number; day?: string }

/** What is known of the day a photo was taken: both ends for a camera date, only the last possible day for a copy. */
export interface Dated { kind: "camera" | "name" | "copy" | "typed" | "none"; from?: string; to?: string }
export interface Kept { photo: Photo; role: Tray; dir?: Dir; date?: Dated }
export interface Fix { photo: Photo; code: "date" | "direction" | "tray"; from: string; to: string }
export interface Ask {
  kind: "selfie" | "turn" | "original" | "old";
  no?: number; dirs?: Dir[];
  before?: string; after?: string; // taken on or before / on or after this day closes the gap
  apart?: boolean; // these photos must be the gap apart from each other
}
export interface Verdict {
  state: "pay" | "ask" | "close" | "wait";
  kept: Kept[]; out: { photo: Photo; faults: Fault[] }[]; fixes: Fix[]; asks: Ask[]; erase: Photo[];
  gap: { ok: boolean; from?: string; to?: string; months: number };
  window: { from: string; to: string };
  cents: number; bonus: boolean; openFrom?: string; minor: boolean;
}

const iso = (ms: number) => new Date(ms).toISOString().slice(0, 10);
export const addDays = (d: string, n: number) => iso(Date.parse(d) + n * 864e5);
export const daysBetween = (a: string, b: string) => Math.round((Date.parse(b) - Date.parse(a)) / 864e5);
export function addMonths(d: string, n: number): string {
  const [y, m, day] = d.split("-").map(Number);
  const last = new Date(Date.UTC(y, m + n, 0)).getUTCDate();
  return iso(Date.UTC(y, m - 1 + n, Math.min(day, last)));
}
export function wholeMonths(a: string, b: string): number {
  if (b < a) return 0;
  let n = (Number(b.slice(0, 4)) - Number(a.slice(0, 4))) * 12 + Number(b.slice(5, 7)) - Number(a.slice(5, 7));
  if (addMonths(a, n) > b) n--;
  return n;
}
export const validDay = (d?: string | null): d is string =>
  !!d && /^\d{4}-\d\d-\d\d$/.test(d) && !Number.isNaN(Date.parse(d)) && iso(Date.parse(d)) === d;
const dashed = (s: string) => `${s.slice(0, 4)}-${s.slice(4, 6)}-${s.slice(6, 8)}`;
const min = <T,>(a: T[]) => a.reduce((x, y) => (y < x ? y : x));
const max = <T,>(a: T[]) => a.reduce((x, y) => (y > x ? y : x));

export function fileNameDay(file: string): { kind: "copy" | "name"; day: string } | null {
  const chat = /IMG-(\d{8})-WA\d+/i.exec(file);
  if (chat && validDay(dashed(chat[1]))) return { kind: "copy", day: dashed(chat[1]) };
  const cam = /(?:^|\D)(20\d{6})[_-]\d{6}/.exec(file);
  if (cam && validDay(dashed(cam[1]))) return { kind: /screen/i.test(file) ? "copy" : "name", day: dashed(cam[1]) };
  return null;
}

export function distance(a: string, b: string): number {
  let n = 0;
  for (let i = 0; i < a.length; i++) {
    let x = parseInt(a[i], 16) ^ parseInt(b[i], 16);
    for (; x; x &= x - 1) n++;
  }
  return n;
}

/** Selfies taken seconds apart look alike, but two camera times of one day are two shots. Alike on different days is one picture with a changed date. */
const twoShots = (a: Measured, b: Measured) => !!a.camera && !!b.camera && a.camera !== b.camera && a.camera.slice(0, 10) === b.camera.slice(0, 10);

/** The directions this photo really shows, the stronger turn first. */
export function turns(m: Measured, limit: number): Dir[] {
  const t: [Dir, number][] = [[m.yaw > 0 ? "left" : "right", Math.abs(m.yaw)], [m.pitch > 0 ? "up" : "down", Math.abs(m.pitch)]];
  return t.filter(([, n]) => n >= limit).sort((a, b) => b[1] - a[1]).map(([d]) => d);
}

function quality(p: Photo, b: Brief): Fault[] {
  const { m } = p, f: Fault[] = [];
  if (p.out) return [{ code: "out" }];
  if (Math.min(m.width, m.height) < b.minSide) f.push({ code: "small", n: Math.min(m.width, m.height) });
  if (m.light < LIMITS.dark) f.push({ code: "dark", n: Math.round(m.light) });
  if (m.glare > LIMITS.glare) f.push({ code: "bright", n: m.glare });
  if (m.sharp < LIMITS.sharp) f.push({ code: "blurred", n: Math.round(m.sharp) });
  if (m.faces === null) f.push({ code: "not-measured" });
  else if (m.faces === 0) f.push({ code: "no-face" });
  else if (m.faces > 1) f.push({ code: "many-faces", n: m.faces });
  else if (m.faceShare < LIMITS.face) f.push({ code: "small-face", n: Math.round(m.faceShare * 100) });
  return f;
}

interface Ctx { b: Brief; birth: string; sent: string; day: string; adult: string; first10: string; first: string; last: string }

/** Is this a photo of the day it was handed in? */
function inSession(p: Photo, c: Ctx): boolean {
  if (!p.m.camera) return false;
  const at = p.at ?? c.sent;
  const hours = (Date.parse(at.slice(0, 19) + "Z") - Date.parse(p.m.camera + "Z")) / 36e5;
  return p.m.camera.slice(0, 10) === at.slice(0, 10) || (hours >= 0 && hours <= LATE_HOURS);
}

/** The date as an old photo, and the fault that keeps it from counting. */
function oldDate(p: Photo, c: Ctx): { date: Dated; fault?: Fault } {
  const typed = validDay(p.typed) && p.typed >= c.birth ? p.typed : undefined; // a day before the birth is a typing mistake
  const camera = p.m.camera?.slice(0, 10);
  const name = fileNameDay(p.file);
  const day = (p.at ?? c.sent).slice(0, 10);
  const bounds = (d: Dated): Fault | undefined => {
    const shown = d.from ?? (typed && d.to && typed < d.to ? typed : d.to);
    if (!shown) return undefined;
    if (shown > day) return { code: "future", day: shown };
    if (shown < c.adult) return { code: "minor", day: shown };
    if (shown < c.first) return { code: "too-old", day: shown };
    if (shown > c.last) return { code: "today", day: shown };
    return undefined;
  };
  const upTo = (kind: Dated["kind"], to: string, code: Code): { date: Dated; fault?: Fault } => {
    const date: Dated = { kind, to };
    return { date, fault: bounds(date) ?? { code, day: to } };
  };
  if (camera) {
    if (camera > day) return { date: { kind: "none" }, fault: { code: "future", day: camera } };
    if (typed && daysBetween(typed, camera) > TYPED_SLACK_DAYS) return upTo("copy", camera, "print");
    const date: Dated = { kind: "camera", from: camera, to: camera };
    return { date, fault: bounds(date) };
  }
  if (name?.kind === "name" && typed && Math.abs(daysBetween(typed, name.day)) <= TYPED_SLACK_DAYS) {
    const date: Dated = { kind: "name", from: name.day, to: name.day };
    return { date, fault: bounds(date) };
  }
  if (name) {
    if (!typed) return upTo("copy", name.day, "no-date");
    if (typed > addDays(name.day, TYPED_SLACK_DAYS)) return upTo("copy", name.day, "typed-after-copy");
    if (!c.b.chatCopies) return upTo("copy", name.day, "copy-refused");
    if (c.adult > c.first10) return upTo("copy", name.day, "copy-age");
    const date: Dated = { kind: "copy", to: name.day };
    return { date, fault: bounds(date) };
  }
  if (!typed) return { date: { kind: "none" }, fault: { code: "no-date" } };
  const date: Dated = { kind: "typed" };
  if (typed < c.adult) return { date, fault: { code: "minor", day: typed } };
  if (typed < c.first) return { date, fault: { code: "too-old", day: typed } };
  if (typed > c.last) return { date, fault: { code: "today", day: typed } };
  return { date, fault: { code: "typed-only", day: typed } };
}

const REPAIRABLE: Code[] = ["typed-only", "copy-refused", "copy-age", "print"];
const RANK: Record<Dated["kind"], number> = { camera: 4, name: 3, copy: 2, typed: 1, none: 0 };

export function judge(set: PhotoSet, b: Brief): Verdict {
  const day = set.sent.slice(0, 10);
  const adult = addMonths(set.birth, b.minAge * 12);
  const first10 = addMonths(day, -b.yearsBack * 12);
  const c: Ctx = { b, birth: set.birth, sent: set.sent, day, adult, first10, first: adult > first10 ? adult : first10, last: addDays(day, -1) };

  // 1. What each photo could be used for, whatever tray it was put in.
  const all = set.photos.map((photo) => {
    const bad = quality(photo, b);
    const now = inSession(photo, c);
    const shows = bad.length ? [] : turns(photo.m, b.turn);
    const old = oldDate(photo, c);
    const fine = !bad.length;
    return {
      photo, bad, now, shows, old, fine,
      recent: fine && now && !shows.length,
      pose: fine && now && shows.length > 0,
      asOld: fine && !now && !old.fault,
      twin: undefined as number | undefined,
    };
  });
  type Item = (typeof all)[number];
  const usable = (x: Item) => x.recent || x.pose || x.asOld;
  const better = (x: Item, y: Item) =>
    Number(usable(y)) - Number(usable(x)) || RANK[y.old.date.kind] - RANK[x.old.date.kind] ||
    y.photo.m.width * y.photo.m.height - x.photo.m.width * x.photo.m.height || y.photo.m.sharp - x.photo.m.sharp || x.photo.no - y.photo.no;
  for (const x of [...all].filter((i) => i.fine).sort(better)) {
    if (x.twin) continue;
    for (const y of all) if (y !== x && y.fine && !y.twin && !twoShots(x.photo.m, y.photo.m) && distance(x.photo.m.hash, y.photo.m.hash) <= LIMITS.same) y.twin = x.photo.no;
  }
  const free = all.filter((x) => x.fine && !x.twin);
  const kept: Kept[] = [];
  const taken = new Set<Item>();
  const keep = (x: Item, role: Tray, dir?: Dir) => {
    taken.add(x);
    kept.push({ photo: x.photo, role, dir, date: role === "old" ? x.old.date : { kind: "camera", from: x.photo.m.camera!.slice(0, 10), to: x.photo.m.camera!.slice(0, 10) } });
  };
  const home = (x: Item) => (x.photo.tray === "recent" ? x.recent : x.photo.tray === "pose" ? x.pose : x.asOld);
  // A photo changes trays only when it is no use where it is and the other tray is short.
  const movable = (x: Item) => !home(x) && !(x.photo.tray === "old" && x.photo.typed);

  // 2. Selfies of today.
  const recent = free.filter((x) => x.photo.tray === "recent" && x.recent);
  if (recent.length < b.recentMin) recent.push(...free.filter((x) => x.recent && movable(x)));
  recent.slice(0, b.recentMax).forEach((x) => keep(x, "recent"));

  // 3. Head turns: every direction once, the most directions, the fewest changed labels.
  const turned = (pool: Item[]) => {
    const lists = DIRS.map((d) => [null, ...pool.filter((x) => x.shows.includes(d))
      .sort((x, y) => Number(y.photo.asked === d) - Number(x.photo.asked === d) || Number(y.shows[0] === d) - Number(x.shows[0] === d)).slice(0, 4)]);
    let best: (Item | null)[] = [null, null, null, null], top = -1;
    for (const l of lists[0]) for (const r of lists[1]) for (const u of lists[2]) for (const w of lists[3]) {
      const pick = [l, r, u, w], got = pick.filter((x): x is Item => !!x);
      if (got.length > b.poseMax || new Set(got).size < got.length) continue;
      const score = pick.reduce((n, x, i) => n + (x ? 100 + (x.photo.asked === DIRS[i] ? 10 : 0) + (x.shows[0] === DIRS[i] ? 1 : 0) : 0), 0);
      if (score > top) { top = score; best = pick; }
    }
    return best;
  };
  const own = free.filter((x) => x.photo.tray === "pose" && x.pose);
  let pose = turned(own);
  if (pose.filter(Boolean).length < b.poseMin) pose = turned([...own, ...free.filter((x) => x.pose && movable(x))]);
  pose.forEach((x, i) => x && keep(x, "pose", DIRS[i]));

  // 4. Old photos, and the gap between them that the dates prove.
  const gapOf = (d: Dated[]): Verdict["gap"] => {
    const to = d.filter((x) => x.to).map((x) => x.to!), from = d.filter((x) => x.from).map((x) => x.from!);
    if (!to.length || !from.length) return { ok: false, months: 0 };
    const a = min(to), z = max(from);
    return { ok: a < z && addMonths(a, b.gapMonths) <= z, from: a, to: z, months: wholeMonths(a, z) };
  };
  let olds = free.filter((x) => x.photo.tray === "old" && x.asOld);
  if (olds.length < b.oldMin || !gapOf(olds.map((x) => x.old.date)).ok) olds.push(...free.filter((x) => x.asOld && movable(x)));
  if (olds.length > b.oldMax) {
    const g = gapOf(olds.map((x) => x.old.date));
    const ends = [olds.find((x) => x.old.date.to === g.from), olds.find((x) => x.old.date.from === g.to)];
    olds = [...olds].sort((x, y) => Number(ends.includes(y)) - Number(ends.includes(x)) || RANK[y.old.date.kind] - RANK[x.old.date.kind]).slice(0, b.oldMax);
  }
  olds.forEach((x) => keep(x, "old"));
  const dates = olds.map((x) => x.old.date);
  const gap = gapOf(dates);

  // 5. Why the others are left out.
  const out = all.filter((x) => !taken.has(x)).map((x) => {
    const { photo } = x, f: Fault[] = [...x.bad];
    if (x.old.fault?.code === "minor") f.unshift(x.old.fault);
    else if (x.twin) f.push({ code: "same-picture", no: x.twin });
    else if (x.fine && photo.tray === "old") f.push(x.old.fault ?? { code: x.now ? "today" : "over" });
    else if (x.fine && !x.now) f.push(photo.m.camera ? { code: "other-day", day: photo.m.camera.slice(0, 10) } : { code: "no-camera-day" });
    else if (x.fine && photo.tray === "recent") f.push({ code: x.pose ? "not-facing" : "over" });
    else if (x.fine) f.push(x.pose ? { code: pose.filter(Boolean).length >= b.poseMax ? "over" : "same-turn" }
      : { code: "small-turn", n: Math.round(Math.max(Math.abs(photo.m.yaw), Math.abs(photo.m.pitch))) });
    return { photo, faults: f };
  });
  const erase = all.filter((x) => x.old.fault?.code === "minor").map((x) => x.photo);

  // 6. What can be put right without asking anybody.
  const fixes: Fix[] = [];
  for (const k of kept) {
    const p = k.photo;
    if (p.tray !== k.role) fixes.push({ photo: p, code: "tray", from: p.tray, to: k.role });
    if (k.role === "pose" && p.asked && p.asked !== k.dir) fixes.push({ photo: p, code: "direction", from: p.asked, to: k.dir! });
    if (k.role === "old" && k.date!.from && validDay(p.typed) && daysBetween(k.date!.from, p.typed) > TYPED_SLACK_DAYS)
      fixes.push({ photo: p, code: "date", from: p.typed, to: k.date!.from });
  }

  fixes.sort((x, y) => x.photo.no - y.photo.no);

  // 7. The shortest list of requests.
  const asks: Ask[] = [];
  const count = (role: Tray) => kept.filter((k) => k.role === role).length;
  for (let i = count("recent"); i < b.recentMin; i++) asks.push({ kind: "selfie" });
  const missing = DIRS.filter((d) => !kept.some((k) => k.dir === d));
  for (let i = count("pose"); i < b.poseMin; i++) asks.push({ kind: "turn", dirs: missing });

  // One new photo closes the gap if it is far enough before the newest or after the oldest.
  const reach = (d: Dated[]): { before?: string; after?: string } => {
    const g = gapOf(d), before = g.to && addMonths(g.to, -b.gapMonths);
    const a = d.filter((x) => x.to).map((x) => x.to!), after = a.length ? addMonths(min(a), b.gapMonths) : undefined;
    return { ...(before && before >= c.first ? { before } : {}), ...(after && after <= c.last ? { after } : {}) };
  };
  const closes = (r: object) => Object.keys(r).length > 0;
  const range = reach(dates);
  const need = Math.max(b.oldMin - olds.length, gap.ok ? 0 : closes(range) ? 1 : 2);
  if (need > 0) {
    const proven = (x: Item): Dated => ({ kind: "camera", from: x.photo.typed, to: x.photo.typed });
    let spare = free.filter((x) => !taken.has(x) && x.photo.tray === "old" && x.old.fault && REPAIRABLE.includes(x.old.fault.code)
      && x.photo.typed! >= c.first && x.photo.typed! <= c.last)
      // Of a paper photo there may be no file at all, so it is the last one to ask for.
      .sort((x, y) => Number(x.old.fault!.code === "print") - Number(y.old.fault!.code === "print") || (x.photo.typed! < y.photo.typed! ? -1 : 1));
    let left = need;
    const original = (x: Item, r = {}) => { asks.push({ kind: "original", no: x.photo.no, ...r }); spare = spare.filter((y) => y !== x); left--; };
    if (!gap.ok) {
      const one = spare.find((x) => gapOf([...dates, proven(x)]).ok);
      const byDay = [...spare].sort((x, y) => (x.photo.typed! < y.photo.typed! ? -1 : 1)), first = byDay[0], final = byDay[byDay.length - 1];
      const two = !one && left > 1 && spare.length > 1 && gapOf([proven(first), proven(final)]).ok;
      if (one) original(one, range);
      else if (two) { original(first); original(final); }
      else if (closes(range)) { asks.push({ kind: "old", ...range }); left--; }
      else {
        const base = left > 1 ? spare.find((x) => closes(reach([...dates, proven(x)]))) : undefined;
        if (base) { const r = reach([...dates, proven(base)]); original(base); asks.push({ kind: "old", ...r }); left--; }
        else { asks.push({ kind: "old", apart: true }, { kind: "old", apart: true }); left -= 2; }
      }
    }
    while (left > 0) if (spare.length) original(spare[0]); else { asks.push({ kind: "old" }); left--; }
  }

  const minor = adult > day;
  const shut = minor || addMonths(c.first, b.gapMonths) > c.last;
  const last = set.photos.reduce((t, p) => Math.max(t, Date.parse(p.at ?? set.sent)), Date.parse(set.sent));
  const bonus = last < Date.parse(b.deadline + "T00:00:00Z");
  const state = shut ? "close" : all.some((x) => x.bad.some((f) => f.code === "not-measured")) ? "wait" : asks.length ? "ask" : "pay";
  return {
    state, kept, out, fixes, asks: shut ? [] : asks, erase, gap, window: { from: c.first, to: c.last },
    cents: money(kept.length, b, bonus), bonus, minor,
    ...(shut ? { openFrom: minor && b.gapMonths === 0 ? adult : addDays(addMonths(adult, b.gapMonths), 1) } : {}),
  };
}

/** What one photo pays, in whole cents, so that the rows of the label sheet add up to the amount on the button. */
export const centsOne = (b: Brief, bonus: boolean) => Math.round((b.centsEach * (100 + (bonus ? b.bonusPct : 0))) / 100);
export const money = (photos: number, b: Brief, bonus: boolean) => photos * centsOne(b, bonus);
/** What the set pays once every request is answered. */
export const afterAsks = (v: Verdict, b: Brief, bonus: boolean) => money(v.kept.length + v.asks.length, b, bonus);

export function briefProblem(b: Brief): string | null {
  const whole: [string, number, number, number][] = [
    ["New selfies, least", b.recentMin, 0, 10], ["New selfies, most", b.recentMax, 1, 10], ["Head turns, least", b.poseMin, 0, 4],
    ["Head turns, most", b.poseMax, 1, 4], ["Old photos, least", b.oldMin, 0, 30], ["Old photos, most", b.oldMax, 1, 30],
    ["Months between oldest and newest", b.gapMonths, 1, 240], ["Years back", b.yearsBack, 1, 30], ["Youngest age in a photo", b.minAge, 0, 30],
    ["Smallest head turn", b.turn, 5, 45], ["Shortest side", b.minSide, 50, 4000], ["Cents for each photo", b.centsEach, 0, 100000], ["Bonus", b.bonusPct, 0, 500],
  ];
  for (const [name, n, lo, hi] of whole) if (!Number.isInteger(n) || n < lo || n > hi) return `${name}: a whole number from ${lo} to ${hi}.`;
  if (b.recentMin > b.recentMax || b.poseMin > b.poseMax || b.oldMin > b.oldMax) return "The least number of photos is above the most.";
  if (b.oldMax < 2) return "A gap needs room for at least 2 old photos.";
  if (b.gapMonths >= b.yearsBack * 12) return "The gap does not fit into the years back.";
  return validDay(b.deadline) ? null : "The bonus deadline is not a date.";
}

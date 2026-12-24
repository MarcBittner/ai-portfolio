import {
  type Change, DAYS, type Evidence, EVIDENCE, type Person, type Plan, type Risk,
} from "./model";

export type Import = { ok: true; plan: Plan; notes: string[] } | { ok: false; errors: string[] };
const RISKS: Risk[] = ["low", "medium", "high"];
export const LIMIT = { changes: 200, people: 15, areas: 15, promises: 20, reviews: 500, text: 120, minutes: 240, bytes: 500_000 };
const DEFAULT_MINUTES = 90;

const fail = (...errors: string[]): Import => ({ ok: false, errors });
const whole = (x: unknown, min: number, max: number): x is number => Number.isInteger(x) && (x as number) >= min && (x as number) <= max;
const text = (x: unknown): x is string => typeof x === "string" && x.trim().length > 0 && x.length <= LIMIT.text;

function csvRows(raw: string): string[][] | null {
  const rows: string[][] = [[]];
  let cell = "", quoted = false;
  const src = raw.replace(/\r\n?/g, "\n").trim();
  for (let i = 0; i < src.length; i++) {
    const ch = src[i];
    if (quoted) {
      if (ch !== '"') cell += ch;
      else if (src[i + 1] === '"') { cell += '"'; i++; }
      else quoted = false;
    } else if (ch === '"') quoted = true;
    else if (ch === "," || ch === "\n") {
      rows[rows.length - 1].push(cell.trim());
      cell = "";
      if (ch === "\n") rows.push([]);
    } else cell += ch;
  }
  if (quoted) return null;
  rows[rows.length - 1].push(cell.trim());
  return rows;
}

type Row = { line: number; get: (column: string) => string };
function table(raw: string, needed: string[]): { rows: Row[] } | { errors: string[] } {
  if (raw.length > LIMIT.bytes) return { errors: ["That is more than 500 KB"] };
  const rows = csvRows(raw);
  if (!rows) return { errors: ["A quoted value is never closed"] };
  const head = rows[0].map((h) => h.toLowerCase());
  const missing = needed.filter((n) => !head.includes(n));
  if (missing.length) return { errors: [`Missing columns: ${missing.join(", ")}`] };
  const body = rows.slice(1).map((cells, i) => ({ cells, line: i + 2 })).filter((r) => r.cells.some(Boolean));
  if (!body.length) return { errors: ["There are no rows under the header"] };
  return { rows: body.map(({ cells, line }) => ({ line, get: (c) => cells[head.indexOf(c)] ?? "" })) };
}

interface Raw { id: string; title: string; author: string; area: string; risk: Risk; lines: number; promise: string; missing: Evidence[]; waited: number }

function fromCsv(raw: string): { rows: Raw[]; notes: string[] } | { errors: string[] } {
  const t = table(raw, ["id", "title", "author", "area", "risk", "lines"]);
  if ("errors" in t) return t;
  const errors: string[] = [], seen = new Set<string>();
  const rows = t.rows.map(({ line, get }): Raw => {
    const say = (m: string) => errors.push(`Line ${line}: ${m}`);
    for (const k of ["id", "title", "author", "area"]) {
      if (!get(k)) say(`${k} is empty`);
      else if (get(k).length > LIMIT.text) say(`${k} is longer than ${LIMIT.text} characters`);
    }
    if (get("promise").length > LIMIT.text) say(`promise is longer than ${LIMIT.text} characters`);
    const id = get("id").replace(/^#/, "");
    if (seen.has(id)) say(`change ${id} appears twice`);
    seen.add(id);
    const risk = get("risk").toLowerCase() as Risk;
    if (!RISKS.includes(risk)) say(`risk "${get("risk")}" is not low, medium or high`);
    const lines = Number(get("lines") || NaN), waited = Number(get("waited") || 0);
    if (!whole(lines, 1, 100_000)) say("lines must be a whole number from 1 to 100000");
    if (!whole(waited, 0, 365)) say("waited must be a whole number of days from 0 to 365");
    const missing = get("missing").toLowerCase().split(/[+;\s]+/).filter(Boolean) as Evidence[];
    const odd = missing.filter((m) => !EVIDENCE.includes(m));
    if (odd.length) say(`missing "${odd.join("+")}" is not plan, tests or run`);
    return { id, title: get("title"), author: get("author"), area: get("area"), risk, lines, promise: get("promise"), missing: [...new Set(missing)], waited };
  });
  return errors.length ? { errors } : { rows, notes: [] };
}

function fromGitHub(list: unknown[], now: Date): { rows: Raw[]; notes: string[] } | { errors: string[] } {
  const errors: string[] = [], rows: Raw[] = [], tags: string[][] = [];
  let drafts = 0, noArea = 0, noRisk = 0;
  list.forEach((x, i) => {
    const p = (x ?? {}) as Record<string, any>;
    if (p.isDraft === true) { drafts++; return; }
    const author = p.author?.login ?? p.author;
    const lines = Number(p.additions) + Number(p.deletions);
    if (!whole(p.number, 1, 1e9) || !text(author) || typeof p.title !== "string" || !whole(lines, 0, 1e7)) {
      errors.push(`Entry ${i + 1}: needs number, title, author, additions and deletions`);
      return;
    }
    const labels: string[] = Array.isArray(p.labels) ? p.labels.map((l: any) => String(l?.name ?? l).slice(0, LIMIT.text)) : [];
    const label = (key: string) => labels.find((l) => l.toLowerCase().startsWith(`${key}:`))?.slice(key.length + 1).trim() ?? "";
    const area = label("area"), risk = label("risk").toLowerCase() as Risk;
    if (!area) noArea++;
    if (!RISKS.includes(risk)) noRisk++;
    const age = Math.floor((now.getTime() - Date.parse(p.createdAt)) / 86_400_000);
    tags.push(labels.map((l) => l.toLowerCase()));
    rows.push({
      id: String(p.number), title: p.title.slice(0, LIMIT.text) || `Change ${p.number}`, author, area: area || "Unsorted",
      risk: RISKS.includes(risk) ? risk : "medium", lines: Math.min(100_000, Math.max(1, lines)), promise: label("promise"),
      missing: [], waited: Number.isFinite(age) ? Math.min(365, Math.max(0, age)) : 0,
    });
  });
  if (new Set(rows.map((r) => r.id)).size < rows.length) errors.push("The same change number appears twice");
  if (errors.length) return { errors };
  if (!rows.length) return { errors: ["There are no open changes in this list"] };
  const n = (k: number, what: string) => `${k} ${k === 1 ? what : what.replace(/^(\w+)/, "$1s")}`;
  const notes: string[] = [];
  if (drafts) notes.push(`${n(drafts, "draft")} left out.`);
  if (noArea) notes.push(`${n(noArea, "change")} without an area label put under Unsorted.`);
  if (noRisk) notes.push(`${n(noRisk, "change")} without a risk label read as medium.`);
  if (tags.some((t) => t.some((l) => l.startsWith("evidence:")))) {
    rows.forEach((r, i) => { r.missing = EVIDENCE.filter((e) => !tags[i].includes(`evidence:${e}`)); });
  } else notes.push("No evidence labels found, so every change counts as complete. Tick what is missing in the table.");
  return { rows, notes };
}

const slug = (name: string, taken: string[]): string => {
  const base = name.toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "x";
  let id = base;
  for (let i = 2; taken.includes(id); i++) id = `${base}-${i}`;
  return id;
};
const same = (a: string, b: string) => a.trim().toLowerCase() === b.trim().toLowerCase();

export const newPerson = (name: string, taken: Person[]): Person =>
  ({ id: slug(name, taken.map((p) => p.id)), name, minutes: DEFAULT_MINUTES, away: [], owns: [] });

/** Accepts a CSV, the output of `gh pr list --json ...`, or a saved plan. Nothing changes unless all of it is valid. */
export function readChanges(raw: string, current: Plan, newTeam: boolean, now = new Date()): Import {
  const src = raw.trim();
  if (!src) return fail("Paste something first");
  if (src.length > LIMIT.bytes) return fail("That is more than 500 KB");
  let got: ReturnType<typeof fromCsv>;
  if (/^[[{]/.test(src)) {
    let json: unknown;
    try { json = JSON.parse(src); } catch { return fail("This is not valid JSON"); }
    if (!Array.isArray(json)) return parsePlan(json);
    got = fromGitHub(json, now);
  } else got = fromCsv(src);
  if ("errors" in got) return { ok: false, errors: got.errors };

  const plan: Plan = newTeam
    ? { areas: [], people: [], promises: [], changes: [], repairs: [], reviews: [], bar: { ...current.bar } }
    : structuredClone({ ...current, changes: [] });
  const fresh = { people: 0, promises: 0 };
  plan.changes = got.rows.map((r): Change => {
    let person = plan.people.find((p) => same(p.name, r.author));
    if (!person) { person = newPerson(r.author.trim(), plan.people); plan.people.push(person); fresh.people++; }
    let area = plan.areas.find((a) => same(a, r.area));
    if (!area) { area = r.area.trim(); plan.areas.push(area); }
    let promise = r.promise ? plan.promises.find((p) => same(p.name, r.promise)) : undefined;
    if (r.promise && !promise) {
      promise = { id: slug(r.promise, plan.promises.map((p) => p.id)), name: r.promise.trim(), due: 4, must: true, kind: "roadmap" };
      plan.promises.push(promise);
      fresh.promises++;
    }
    return { ...r, author: person.id, area, promise: promise?.id ?? null, ready: 0 };
  });
  const notes = [...got.notes];
  if (fresh.people) notes.push(`${fresh.people} new on the team, each with ${DEFAULT_MINUTES} review minutes a day: set their hours and tick who may approve what.`);
  if (fresh.promises) notes.push(`${fresh.promises} new promise${fresh.promises > 1 ? "s" : ""}, due Friday until you set the day.`);
  if (!plan.promises.length) notes.push("No change belongs to a promise yet. Add one, then link changes to it.");
  const checked = parsePlan(plan);
  return checked.ok ? { ...checked, notes } : checked;
}

export function readReviews(raw: string, current: Plan): Import {
  if (!raw.trim()) return fail("Paste something first");
  const t = table(raw, ["reviewer", "change", "area", "risk", "lines", "minutes"]);
  if ("errors" in t) return { ok: false, errors: t.errors };
  const errors: string[] = [];
  const reviews = t.rows.map(({ line, get }, i) => {
    const say = (m: string) => errors.push(`Line ${line}: ${m}`);
    const who = current.people.find((p) => same(p.name, get("reviewer")));
    if (!who) say(`reviewer "${get("reviewer")}" is not on the team`);
    if (!text(get("change"))) say("change is empty or too long");
    if (!text(get("area"))) say("area is empty or too long");
    const risk = get("risk").toLowerCase() as Risk;
    if (!RISKS.includes(risk)) say(`risk "${get("risk")}" is not low, medium or high`);
    const lines = Number(get("lines") || NaN), minutes = Number(get("minutes") || NaN);
    if (!whole(lines, 1, 100_000)) say("lines must be a whole number from 1 to 100000");
    if (!whole(minutes, 1, 2400)) say("minutes must be a whole number from 1 to 2400");
    return { id: `r${i + 1}`, reviewer: who?.id ?? "", change: get("change").replace(/^#/, ""), area: get("area"), risk, lines, minutes,
      escaped: /^(yes|true|1|y)$/i.test(get("escaped")) };
  });
  if (errors.length) return { ok: false, errors };
  if (reviews.length > LIMIT.reviews) return fail(`More than ${LIMIT.reviews} reviews`);
  return { ok: true, plan: { ...current, reviews }, notes: [] };
}

export const exportPlan = (plan: Plan): string => JSON.stringify(plan, null, 1);

/** Checks a plan from a file or from this browser's storage before anything is computed from it. */
export function parsePlan(x: unknown): Import {
  const p = x as Plan;
  const errors: string[] = [];
  const need = (ok: boolean, message: string) => { if (!ok && errors.length < 12) errors.push(message); };
  if (!p || typeof p !== "object" || !(["areas", "people", "promises", "changes", "repairs", "reviews"] as const).every((k) => Array.isArray(p[k])) || !p.bar) {
    return fail("This is not a saved plan");
  }
  const items = [...p.people, ...p.promises, ...p.changes, ...p.repairs, ...p.reviews] as unknown[];
  if (items.some((i) => !i || typeof i !== "object")) return fail("This is not a saved plan");
  const unique = (ids: unknown[]) => new Set(ids).size === ids.length;
  need(p.people.length <= LIMIT.people, `More than ${LIMIT.people} people`);
  need(p.changes.length <= LIMIT.changes, `More than ${LIMIT.changes} changes`);
  need(p.areas.length <= LIMIT.areas, `More than ${LIMIT.areas} areas`);
  need(p.promises.length <= LIMIT.promises, `More than ${LIMIT.promises} promises`);
  need(p.reviews.length <= LIMIT.reviews && p.repairs.length <= LIMIT.areas, "Too many reviews or repairs");
  need(p.areas.every(text) && unique(p.areas), "Area names must be unique and not empty");
  for (const [what, all] of [["people", p.people], ["promises", p.promises], ["changes", p.changes], ["repairs", p.repairs]] as const) {
    need(all.every((i) => text(i.id)) && unique(all.map((i) => i.id)), `Every id under ${what} must be unique and not empty`);
  }
  const people = new Set(p.people.map((i) => i.id)), promises = new Set(p.promises.map((i) => i.id)), areas = new Set(p.areas);
  for (const i of p.people) {
    need(text(i.name), "A person has no name");
    need(whole(i.minutes, 0, LIMIT.minutes), `${i.name}: review minutes must be from 0 to ${LIMIT.minutes}`);
    need(Array.isArray(i.away) && i.away.every((d) => whole(d, 0, DAYS - 1)), `${i.name}: a day away is outside the two weeks`);
    need(Array.isArray(i.owns) && i.owns.every((a) => areas.has(a)), `${i.name}: approves an area that does not exist`);
  }
  for (const i of p.promises) {
    need(text(i.name) && whole(i.due, 0, DAYS - 1) && typeof i.must === "boolean" && ["roadmap", "health"].includes(i.kind), `Promise ${i.id}: name, day or kind is wrong`);
  }
  for (const i of p.changes) {
    need(text(i.title) && whole(i.lines, 1, 100_000) && RISKS.includes(i.risk) && whole(i.ready, 0, DAYS - 1) && whole(i.waited, 0, 365)
      && Array.isArray(i.missing) && unique(i.missing) && i.missing.every((e) => EVIDENCE.includes(e)), `Change ${i.id}: a value is wrong`);
    need(people.has(i.author) && areas.has(i.area) && (i.promise === null || promises.has(i.promise)), `Change ${i.id}: author, area or promise does not exist`);
  }
  for (const i of p.repairs) {
    need(text(i.test) && whole(i.minutes, 1, 2400) && people.has(i.holder) && areas.has(i.area), `Flaky test ${i.id}: a value is wrong`);
  }
  for (const i of p.reviews) {
    need(text(i.id) && text(i.change) && text(i.area) && people.has(i.reviewer) && RISKS.includes(i.risk) && whole(i.lines, 1, 100_000) && whole(i.minutes, 1, 2400)
      && typeof i.escaped === "boolean", `Review ${i.id}: a value is wrong`);
  }
  for (const r of RISKS) need(whole(p.bar[r], 50, 2000), `Reading pace for ${r} risk must be from 50 to 2000 lines an hour`);
  return errors.length ? { ok: false, errors } : { ok: true, plan: p, notes: [] };
}

import { createHash } from "node:crypto";
import { linesOf, proveLesson, withLines } from "../proof/prove.ts";
import { lessonFromJson } from "../proof/text.ts";
import type { Lesson, Report } from "../proof/types.ts";
import type { Db, Tx } from "./db.ts";
import { type Child, children, reserveLesson } from "./stored.ts";
import { type Tokens, type Writer, textsFrom } from "./writer.ts";

/**
 * Every step is a plain function: it reads, asks the writer or proves, and returns what to store and which steps come
 * next. It does not know who runs it. The small worker (src/run/worker.ts) and the job tasks (src/trigger) both do.
 */
export type StepName = "write_core" | "prove_core" | "repair_core" | "write_theme" | "prove_lesson" | "repair_lesson" | "publish" | "place_reserve";
export type Step = { name: StepName; subject: string; input: Record<string, string | number>; dueAt: Date; notBefore?: Date | null };
export type Ctx = { db: Db; writer: Writer };
export type Outcome = { tokens: Tokens; store: (t: Tx) => Promise<Step[]> };

export const MAX_REPAIRS = 2;
/** A reserve lesson is put in place this long before the child starts. */
export const RESERVE_MINUTES = 30;
const ASKS: StepName[] = ["write_core", "repair_core", "write_theme", "repair_lesson"];
export const asksWriter = (n: StepName) => ASKS.includes(n);

export const hashOf = (text: string) => createHash("sha256").update(text, "utf8").digest("hex");
/** lesson (or core) + step + hash of the input */
export const stepKey = (s: Pick<Step, "subject" | "name" | "input">) =>
  `${s.subject}/${s.name}/${hashOf(JSON.stringify(Object.entries(s.input).sort(([a], [b]) => (a < b ? -1 : 1)))).slice(0, 16)}`;

const NONE: Tokens = { in: 0, out: 0 };
const nothing: Outcome = { tokens: NONE, store: async () => [] };

type LessonRow = { id: string; child_id: number; due_at: Date; status: string; body: string | null; core: string };
const LESSON = "select l.id, l.child_id, l.due_at, l.status, l.body, c.core from lesson l join child c on c.id = l.child_id";

async function coreRow(q: Db | Tx, id: string) {
  const { rows } = await q.query("select id, body, status from core where id = $1", [id]);
  return rows[0] as { id: string; body: string; status: string };
}
async function lessonRow(q: Db | Tx, id: string, lock = false) {
  const { rows } = await q.query(`${LESSON} where l.id = $1${lock ? " for update of l" : ""}`, [id]);
  return rows[0] as LessonRow;
}

async function saveProof(t: Tx, hash: string, r: Report, micros: number): Promise<number> {
  const { rows } = await t.query(
    "insert into proof (text_hash, verdict, engine, lines, wrong, not_checked, words, report, micros) values ($1, $2, $3, $4, $5, $6, $7, $8, $9) returning id",
    [hash, r.verdict, r.engine, r.counts.total, r.counts.wrong, r.counts.not_checked, r.counts.words, JSON.stringify(r), micros],
  );
  return rows[0].id;
}
const saveVersion = (t: Tx, subject: string, tryNo: number, body: string, by: string, changed: string[] = [], proof: number | null = null) =>
  t.query("insert into version (subject, try, body, text_hash, made_by, changed, proof_id) values ($1, $2, $3, $4, $5, $6, $7)", [subject, tryNo, body, hashOf(body), by, JSON.stringify(changed), proof]);

function timed(lesson: Lesson, core?: Lesson) {
  const t = performance.now();
  const report = proveLesson(lesson, core);
  return { report, micros: Math.round((performance.now() - t) * 1000) };
}
const problemOf = (r: Report) => r.lines.find((l) => l.verdict === "wrong") ?? r.lines.find((l) => l.verdict === "not_checked") ?? null;
const attachProof = (t: Tx, subject: string, tryNo: number, proof: number, r: Report) =>
  t.query("update version set proof_id = $3, problem = $4 where id = (select max(id) from version where subject = $1 and try = $2)", [subject, tryNo, proof, JSON.stringify(problemOf(r))]);

export async function writeCore({ writer }: Ctx, s: Step): Promise<Outcome> {
  const { skill, grade } = s.input as { skill: string; grade: number };
  const { data, tokens } = await writer({ kind: "core", core: s.subject, skill, grade });
  const lesson: Lesson = { ...lessonFromJson(data), id: s.subject, grade };
  const body = JSON.stringify(lesson);
  return { tokens, store: async (t) => {
    await t.query("update core set body = $2, text_hash = $3, status = 'proving' where id = $1", [s.subject, body, hashOf(body)]);
    await saveVersion(t, s.subject, 0, body, "writer");
    return [{ name: "prove_core", subject: s.subject, input: { hash: hashOf(body), try: 0 }, dueAt: s.dueAt }];
  } };
}

export async function proveCore({ db }: Ctx, s: Step): Promise<Outcome> {
  const tryNo = Number(s.input.try);
  const core = await coreRow(db, s.subject);
  const { report, micros } = timed(JSON.parse(core.body));
  return { tokens: NONE, store: async (t) => {
    await attachProof(t, s.subject, tryNo, await saveProof(t, String(s.input.hash), report, micros), report);
    const status = (x: string) => t.query("update core set status = $2 where id = $1", [s.subject, x]);
    const { rows } = await t.query(`${LESSON} where c.core = $1 and l.status <> 'published'`, [s.subject]);
    const waiting = rows as LessonRow[];
    if (report.verdict === "passed") {
      await status("proved");
      const all = new Map(children().map((c) => [c.id, c]));
      return waiting.map((l) => ({ name: "write_theme" as const, subject: l.id, input: { core: String(s.input.hash), theme: all.get(l.id)!.theme }, dueAt: l.due_at }));
    }
    if (report.verdict === "failed" && tryNo < MAX_REPAIRS) {
      await status("repairing");
      return [{ name: "repair_core", subject: s.subject, input: { hash: String(s.input.hash), try: tryNo + 1 }, dueAt: s.dueAt }];
    }
    const person = report.verdict === "needs_person";
    await status(person ? "needs_person" : "gave_up");
    const steps: Step[] = [];
    for (const l of waiting) steps.push(await toReserve(t, l, person));
    return steps;
  } };
}

/** Asks for the wrong lines only. Anything else in the answer is ignored. */
async function repair(ctx: Ctx, subject: string, body: string, tryNo: number, core?: Lesson) {
  const lesson: Lesson = JSON.parse(body);
  const wrong = proveLesson(lesson, core).lines.filter((l) => l.verdict === "wrong");
  const { data, tokens } = await ctx.writer({ kind: "repair", subject, try: tryNo, lines: wrong.map((l) => ({ id: l.id, text: l.text, reason: l.reason ?? "" })), context: body });
  const answer = textsFrom(data);
  const changed = wrong.map((l) => l.id).filter((id) => Object.hasOwn(answer, id));
  return { tokens, changed, body: JSON.stringify(withLines(lesson, Object.fromEntries(changed.map((id) => [id, answer[id]!])))) };
}

export async function repairCore(ctx: Ctx, s: Step): Promise<Outcome> {
  const tryNo = Number(s.input.try);
  const r = await repair(ctx, s.subject, (await coreRow(ctx.db, s.subject)).body, tryNo);
  return { tokens: r.tokens, store: async (t) => {
    await t.query("update core set body = $2, text_hash = $3, status = 'proving' where id = $1", [s.subject, r.body, hashOf(r.body)]);
    await saveVersion(t, s.subject, tryNo, r.body, "repair", r.changed);
    return [{ name: "prove_core", subject: s.subject, input: { hash: hashOf(r.body), try: tryNo }, dueAt: s.dueAt }];
  } };
}

/** The lines a theme may touch: what is spoken and what is read as a sentence. */
const themeLines = (core: Lesson) => Object.fromEntries(linesOf(core).filter((l) => /\.(say|question|hint)$/.test(l.id)).map((l) => [l.id, l.text]));

export async function writeTheme({ db, writer }: Ctx, s: Step): Promise<Outcome> {
  const l = await lessonRow(db, s.subject);
  if (l.status === "published") return nothing;
  const core: Lesson = JSON.parse((await coreRow(db, l.core)).body);
  const open = themeLines(core);
  const theme = String(s.input.theme);
  const { data, tokens } = await writer({ kind: "theme", child: l.child_id, id: l.id, theme, lines: open });
  const lines = Object.fromEntries(Object.entries(textsFrom(data)).filter(([id]) => Object.hasOwn(open, id)));
  const body = JSON.stringify({ ...withLines(core, lines), id: l.id, child: l.child_id, theme });
  return { tokens, store: (t) => saveLesson(t, s, body, 0, "theme", Object.keys(lines)) };
}

async function saveLesson(t: Tx, s: Step, body: string, tryNo: number, by: string, changed: string[]): Promise<Step[]> {
  const { rowCount } = await t.query("update lesson set body = $2, status = 'proving' where id = $1 and status <> 'published'", [s.subject, body]);
  if (!rowCount) return [];
  await saveVersion(t, s.subject, tryNo, body, by, changed);
  return [{ name: "prove_lesson", subject: s.subject, input: { hash: hashOf(body), try: tryNo }, dueAt: s.dueAt }];
}

export async function proveThemed({ db }: Ctx, s: Step): Promise<Outcome> {
  const tryNo = Number(s.input.try);
  const l = await lessonRow(db, s.subject);
  if (l.status === "published" || !l.body) return nothing;
  const { report, micros } = timed(JSON.parse(l.body), JSON.parse((await coreRow(db, l.core)).body));
  return { tokens: NONE, store: async (t) => {
    if ((await lessonRow(t, s.subject, true)).status === "published") return [];
    const hash = String(s.input.hash);
    await attachProof(t, s.subject, tryNo, await saveProof(t, hash, report, micros), report);
    if (report.verdict === "passed") return [{ name: "publish", subject: s.subject, input: { hash }, dueAt: s.dueAt }];
    if (report.verdict === "failed" && tryNo < MAX_REPAIRS) {
      await t.query("update lesson set status = 'repairing' where id = $1", [s.subject]);
      return [{ name: "repair_lesson", subject: s.subject, input: { hash, try: tryNo + 1 }, dueAt: s.dueAt }];
    }
    const person = report.verdict === "needs_person";
    return [await toReserve(t, l, person)];
  } };
}

export async function repairLesson(ctx: Ctx, s: Step): Promise<Outcome> {
  const tryNo = Number(s.input.try);
  const l = await lessonRow(ctx.db, s.subject);
  if (l.status === "published" || !l.body) return nothing;
  const r = await repair(ctx, s.subject, l.body, tryNo, JSON.parse((await coreRow(ctx.db, l.core)).body));
  return { tokens: r.tokens, store: (t) => saveLesson(t, s, r.body, tryNo, "repair", r.changed) };
}

export async function publish(_: Ctx, s: Step): Promise<Outcome> {
  return { tokens: NONE, store: async (t) => {
    await t.query("select 1 from night where id = 1 for update");
    await t.query("update lesson set status = 'published', published_at = coalesce(night_clock(), now()) where id = $1 and status <> 'published' and text_hash = $2", [s.subject, s.input.hash]);
    await settle(t);
    return [];
  } };
}

/** Gives up on the draft and asks for the reserve lesson at once. */
async function toReserve(t: Tx, l: LessonRow, person: boolean): Promise<Step> {
  await t.query("update lesson set status = 'needs_person', waits_for_person = $2, note = $3 where id = $1 and status <> 'published'", [l.id, person, person ? "A line could not be checked" : "Still wrong after two repairs"]);
  return { name: "place_reserve", subject: l.id, input: { core: l.core, now: 1 }, dueAt: l.due_at };
}

export async function placeReserve({ db }: Ctx, s: Step): Promise<Outcome> {
  const l = await lessonRow(db, s.subject);
  if (l.status === "published") return nothing;
  const lesson: Lesson = { ...reserveLesson(l.core), id: `reserve-${l.id}`, child: l.child_id };
  const body = JSON.stringify(lesson);
  // It was proved when it was approved. It is proved again now, because this is the text that the child gets.
  const { report, micros } = timed(lesson);
  return { tokens: NONE, store: async (t) => {
    await t.query("select 1 from night where id = 1 for update");
    if ((await lessonRow(t, s.subject, true)).status === "published") return [];
    const proof = await saveProof(t, hashOf(body), report, micros);
    await saveVersion(t, s.subject, 0, body, "reserve", [], proof);
    if (report.verdict !== "passed") throw new Error(`the reserve lesson for ${l.id} did not pass`);
    await t.query("update lesson set body = $2, source = 'reserve', status = 'published', published_at = coalesce(night_clock(), now()), note = coalesce(note, 'Not ready 30 minutes before the start') where id = $1", [l.id, body]);
    await settle(t);
    return [];
  } };
}

/** Drops work that no child needs any more, and ends the night when every child has a lesson. */
async function settle(t: Tx) {
  await t.query(`update step s set status = 'skipped' where s.status = 'ready' and (
    exists (select from lesson l where l.id = s.subject and l.status = 'published')
    or (exists (select from core k where k.id = s.subject)
        and not exists (select from lesson l join child c on c.id = l.child_id where c.core = s.subject and l.status <> 'published')))`);
  await t.query("update night set finished_at = clock_timestamp() where id = 1 and finished_at is null and not exists (select from lesson where status <> 'published')");
}

export const STEPS: Record<StepName, (ctx: Ctx, s: Step) => Promise<Outcome>> = {
  write_core: writeCore, prove_core: proveCore, repair_core: repairCore, write_theme: writeTheme,
  prove_lesson: proveThemed, repair_lesson: repairLesson, publish, place_reserve: placeReserve,
};

/** The first steps of a night: write each core once, and a reserve step for every child that waits until it is needed. */
export function firstSteps(lessons: { id: string; core: string; due_at: Date }[], all: Child[]): Step[] {
  const cores = new Map<string, Step>();
  for (const l of lessons) {
    const c = all.find((x) => x.id === l.id)!;
    const s = cores.get(l.core);
    if (!s) cores.set(l.core, { name: "write_core", subject: l.core, input: { skill: c.skill, grade: c.grade }, dueAt: l.due_at });
    else if (l.due_at < s.dueAt) s.dueAt = l.due_at;
  }
  const reserve = lessons.map((l): Step => ({ name: "place_reserve", subject: l.id, input: { core: l.core }, dueAt: l.due_at, notBefore: new Date(l.due_at.getTime() - RESERVE_MINUTES * 60_000) }));
  return [...cores.values(), ...reserve];
}

import { type Db, type Tx, tx } from "./db.ts";
import { enqueue } from "./queue.ts";
import { firstSteps } from "./steps.ts";
import { type Child, children } from "./stored.ts";

/** The invented night. The clock shows New York time and starts at 4:00. */
export const NIGHT = "2026-03-03";
export const CLOCK_ZONE = "America/New_York";
export const RATE = 300;

/** The invented parent of a child in the row level security demo. */
export const familyOf = (child: number) => `00000000-0000-4000-8000-${String(child).padStart(12, "0")}`;

/** Empties the night and puts the 40 children back. With start, the first steps are queued at once. */
export async function resetNight(db: Db, o: { start: boolean; writerDown?: boolean; rate?: number; children?: Child[]; by?: string }) {
  const all = o.children ?? children();
  await tx(db, async (t) => {
    await t.query("truncate night, version, ledger, step, core, lesson, proof, family_member, child restart identity cascade");
    await t.query("delete from worker where ended_at is not null");
    await t.query("insert into night (id, clock_start, rate, writer_down, started_by) values (1, ($1::date + time '04:00') at time zone $2, $3, $4, $5)", [NIGHT, CLOCK_ZONE, o.rate ?? RATE, o.writerDown ?? false, o.by || null]);
    for (const c of all) {
      await t.query("insert into child values ($1, $2, $3, $4, $5, $6, $7)", [c.child, c.grade, c.skill, c.core, c.theme, c.tz, c.start]);
      await t.query("insert into family_member values ($1, $2)", [familyOf(c.child), c.child]);
      await t.query("insert into lesson (id, child_id, due_at) select $1, id, ($3::date + starts) at time zone time_zone from child where id = $2", [c.id, c.child, NIGHT]);
    }
    if (o.start) await start(t, all);
  });
}

async function start(t: Tx, all: Child[]) {
  const { rows } = await t.query("update lesson l set status = 'writing' from child c where c.id = l.child_id returning l.id, l.due_at, c.core");
  await t.query("insert into core (id) select distinct core from child");
  await enqueue(t, firstSteps(rows, all));
  await t.query("update night set started_at = clock_timestamp() where id = 1");
}

export type Problem = { id: string; label: string; text: string; reason?: string; verdict: string } | null;
export type LessonState = "waiting" | "writing" | "proving" | "repairing" | "ready" | "reserve" | "person";
export type LessonView = {
  child: number; id: string; grade: number; skill: string; theme: string; start: string; zone: string; startsOnClock: string; state: LessonState;
  problem: Problem; note: string | null; readyAt: string | null; core: string; notChecked: number | null; lines: number | null;
};
export type NightState = {
  run: string; by: "you" | "another" | null; started: boolean; finished: boolean; clock: string; clockMs: number; rate: number; seconds: number | null;
  writer: { down: boolean; refusals: number; paused: boolean; askAgainAt: string | null };
  workers: { pid: number; from: string; how: string | null; until: string | null }[];
  lessons: LessonView[];
  counts: { worked: number; wrong: number; notChecked: number; words: number; linesPerSecond: number | null };
  ledger: { calls: number; finishedCalls: number; refused: number; lostCalls: number; lostSteps: number; finishedTwice: number; steps: number; tokensIn: number; tokensOut: number; callsPerReady: number | null; cores: number; coreCallsSaved: number; ready: number; reserve: number; person: number };
};

const ON_CLOCK = (x: string) => `to_char(${x} at time zone '${CLOCK_ZONE}', 'FMHH24:MI')`;

export async function nightState(db: Db, visitor?: string): Promise<NightState | null> {
  const [night, lessons, proofs, ledger, workers] = await Promise.all([
    db.query(`select run, started_by, rate, started_at is not null as started, finished_at is not null as finished, ${ON_CLOCK("night_clock()")} as clock,
      extract(epoch from night_clock()) * 1000 as clock_ms, writer_down, refusals, ${ON_CLOCK("ask_again_at")} as ask_again, extract(epoch from finished_at - started_at)::float8 as seconds from night where id = 1`),
    db.query(`select l.id, l.status, l.source, l.note, l.waits_for_person, c.id as child, c.grade, c.skill, c.theme, c.core, to_char(c.starts, 'FMHH24:MI') as start, c.time_zone,
        ${ON_CLOCK("l.due_at")} as on_clock, ${ON_CLOCK("l.published_at")} as ready_at, k.status as core_status, p.lines, p.not_checked,
        (select v.problem from version v where v.subject in (l.id, c.core) and v.problem is not null and v.problem <> 'null'::jsonb order by v.id limit 1) as problem
      from lesson l join child c on c.id = l.child_id left join core k on k.id = c.core
      left join lateral (select lines, not_checked from proof where text_hash = l.text_hash order by id desc limit 1) p on true
      order by l.due_at, c.id`),
    db.query(`select coalesce(sum(lines - words - not_checked), 0) as worked, coalesce(sum(wrong), 0) as wrong, coalesce(sum(not_checked), 0) as not_checked,
        coalesce(sum(words), 0) as words, coalesce(sum(lines), 0) as lines, coalesce(sum(micros), 0) as micros from proof`),
    db.query(`select count(*) filter (where asks_writer) as calls, count(*) filter (where asks_writer and outcome = 'done') as finished_calls,
        count(*) filter (where asks_writer and outcome = 'refused') as refused, count(*) filter (where asks_writer and outcome = 'lost') as lost_calls,
        count(*) filter (where outcome = 'lost') as lost_steps, count(distinct step_id) filter (where outcome = 'done') as steps,
        count(*) filter (where name = 'write_core' and outcome = 'done') as core_calls,
        count(distinct subject) filter (where name = 'write_theme' and outcome = 'done') as themed,
        coalesce(sum(tokens_in), 0) as tokens_in, coalesce(sum(tokens_out), 0) as tokens_out,
        (select count(distinct a.step_id) from ledger a join ledger b on b.step_id = a.step_id and b.id > a.id where a.outcome = 'done') as finished_twice from ledger`),
    db.query(`select pid, ${ON_CLOCK("clock_at")} as from_clock, ended_how, to_char(ended_at, 'HH24:MI:SS') as until, to_char(started_at, 'HH24:MI:SS') as from_real from worker order by id desc limit 4`),
  ]);
  const n = night.rows[0];
  if (!n) return null;
  const state = (r: Record<string, unknown>): LessonState => {
    if (r.waits_for_person) return "person";
    if (r.status === "published") return r.source === "reserve" ? "reserve" : "ready";
    if (r.status === "needs_person") return "reserve";
    if (r.status === "writing" && (r.core_status === "proving" || r.core_status === "repairing")) return r.core_status;
    return r.status as LessonState;
  };
  const views: LessonView[] = lessons.rows.map((r) => ({
    child: r.child, id: r.id, grade: r.grade, skill: r.skill, theme: r.theme, core: r.core, start: r.start, zone: r.time_zone, startsOnClock: r.on_clock,
    state: state(r), problem: r.problem, note: r.note, readyAt: r.ready_at, lines: r.lines, notChecked: r.not_checked,
  }));
  const p = proofs.rows[0];
  const l = ledger.rows[0];
  const count = (s: LessonState) => views.filter((v) => v.state === s).length;
  const ready = count("ready");
  return {
    run: n.run, by: !n.started_by || !visitor ? null : n.started_by === visitor ? "you" : "another", started: n.started, finished: n.finished, clock: n.clock, clockMs: Number(n.clock_ms), rate: n.rate, seconds: n.seconds,
    writer: { down: n.writer_down, refusals: n.refusals, paused: n.refusals >= 5, askAgainAt: n.ask_again },
    workers: workers.rows.map((w) => ({ pid: w.pid, from: w.from_real, how: w.ended_how, until: w.until })),
    lessons: views,
    counts: { worked: p.worked, wrong: p.wrong, notChecked: p.not_checked, words: p.words, linesPerSecond: Number(p.micros) ? Math.round((Number(p.lines) / Number(p.micros)) * 1e6) : null },
    ledger: {
      calls: l.calls, finishedCalls: l.finished_calls, refused: l.refused, lostCalls: l.lost_calls, lostSteps: l.lost_steps, finishedTwice: l.finished_twice, steps: l.steps,
      tokensIn: Number(l.tokens_in), tokensOut: Number(l.tokens_out), callsPerReady: ready ? l.calls / ready : null,
      cores: l.core_calls, coreCallsSaved: Math.max(0, l.themed - l.core_calls), ready, reserve: count("reserve"), person: count("person"),
    },
  };
}

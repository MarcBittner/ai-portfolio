import type { Db } from "../pipeline/db.ts";
import type { Lesson, Report } from "../proof/types.ts";

export type Version = { subject: string; try: number; madeBy: "writer" | "theme" | "repair" | "reserve"; changed: string[]; hash: string; lesson: Lesson; report: Report | null };
export type LessonDetail = { child: number; id: string; core: string; sharedWith: number[]; versions: Version[]; steps: { name: string; outcome: string | null; clock: string; asksWriter: boolean; pid: number }[] };

/** Every text this child's lesson has had, the core first, each with its proof. */
export async function lessonDetail(db: Db, child: number): Promise<LessonDetail | null> {
  const { rows } = await db.query("select l.id, c.core, (select array_agg(o.id order by o.id) from child o where o.core = c.core and o.id <> c.id) as others from lesson l join child c on c.id = l.child_id where c.id = $1", [child]);
  const l = rows[0];
  if (!l) return null;
  const versions = await db.query("select v.subject, v.try, v.made_by, v.changed, v.text_hash, v.body, p.report from version v left join proof p on p.id = v.proof_id where v.subject in ($1, $2) order by v.subject = $1, v.id", [l.id, l.core]);
  const steps = await db.query("select name, outcome, asks_writer, worker_pid, to_char(clock_at at time zone 'America/New_York', 'FMHH24:MI') as clock from ledger where subject in ($1, $2) order by id limit 200", [l.id, l.core]);
  return {
    child, id: l.id, core: l.core, sharedWith: l.others ?? [],
    versions: versions.rows.map((v) => ({ subject: v.subject, try: v.try, madeBy: v.made_by, changed: v.changed, hash: v.text_hash, lesson: JSON.parse(v.body), report: v.report })),
    steps: steps.rows.map((s) => ({ name: s.name, outcome: s.outcome, clock: s.clock, asksWriter: s.asks_writer, pid: s.worker_pid })),
  };
}

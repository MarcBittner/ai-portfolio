import { randomUUID } from "node:crypto";
import { BadDefinition, parse } from "./definition.js";
import { answer, passTime, start } from "./engine.js";
import { readByRules } from "./reader.js";
import { APPROVED, ASKED, FEBRUARY, PAID, TODAY, V3, V4 } from "./sample.js";
import { type Db, tx } from "./store.js";
import { MARK, check } from "./upgrade.js";

const TEMPLATE = "template";
const TABLES = ["versions", "runs", "journal", "asks", "plans", "jobs", "outside"] as const;
const MAX_SPACES = 150;

/** The sample is made by the engine itself: events come in, people answer, time passes. */
export async function makeTemplate(db: Db): Promise<void> {
  await db.query("delete from spaces where id = $1", [TEMPLATE]);
  await db.query("insert into spaces (id, clock, live, draft) values ($1, $2, 3, $3)", [TEMPLATE, FEBRUARY, V4]);
  await db.query("insert into versions values ($1, 3, $2)", [TEMPLATE, V3]);
  const begin = async (events: typeof PAID, yes: boolean) => {
    for (const e of events) {
      const { run } = await start(db, TEMPLATE, e.source, e.event, readByRules);
      const ask = (await db.query("select id from asks where space = $1 and run = $2 and state = 'open'", [TEMPLATE, run])).rows[0];
      if (yes) await answer(db, TEMPLATE, ask.id, true);
    }
  };
  await begin(PAID, true);
  await passTime(db, TEMPLATE, TODAY);
  await begin(APPROVED, true);
  await begin(ASKED, false);
  await check(db, TEMPLATE, V4, readByRules);
}

const columns = async (db: Db, table: string): Promise<string> =>
  (await db.query("select string_agg(quote_ident(column_name), ', ' order by ordinal_position) as c from information_schema.columns where table_name = $1 and table_schema = current_schema() and column_name not in ('space', 'seq')", [table])).rows[0].c;

export async function createSpace(db: Db): Promise<string> {
  const id = randomUUID();
  const cols = await Promise.all(TABLES.map((t) => columns(db, t)));
  await tx(db, async (c) => {
    await c.query("insert into spaces (id, clock, live, draft) select $1, clock, live, draft from spaces where id = $2", [id, TEMPLATE]);
    for (const [i, t] of TABLES.entries()) {
      await c.query(`insert into ${t} (space, ${cols[i]}) select $1, ${cols[i]} from ${t} where space = $2${t === "journal" ? " order by seq" : ""}`, [id, TEMPLATE]);
    }
  });
  await db.query("delete from spaces where id in (select id from spaces where id <> $1 order by seen desc offset $2)", [TEMPLATE, MAX_SPACES]);
  return id;
}

/** Everything of one visitor, for the visitor's own browser to keep. The server may be stopped and start empty. */
export async function dump(db: Db, space: string): Promise<string> {
  const parts = await Promise.all(TABLES.map(async (t) => (await db.query(`select coalesce(json_agg(row_to_json(x)${t === "journal" ? " order by x.seq" : ""}), '[]') as rows from ${t} x where space = $1`, [space])).rows[0].rows));
  const own = (await db.query("select clock, live, draft from spaces where id = $1", [space])).rows[0];
  return JSON.stringify({ space: own, ...Object.fromEntries(TABLES.map((t, i) => [t, parts[i]])) });
}

export async function restore(db: Db, saved: unknown): Promise<string> {
  const refuse = () => new BadDefinition([{ line: null, text: "The saved work in this browser cannot be read." }]);
  const s = saved as { space?: { clock?: unknown; live?: unknown; draft?: unknown } } & Partial<Record<(typeof TABLES)[number], unknown>>;
  if (!s?.space || typeof s.space.draft !== "string" || TABLES.some((t) => !Array.isArray(s[t]) || (s[t] as unknown[]).length > 1500)) throw refuse();
  const id = randomUUID();
  const cols = await Promise.all(TABLES.map((t) => columns(db, t)));
  try {
    for (const v of s.versions as { source: string }[]) parse(v.source);
    await tx(db, async (c) => {
      await c.query("insert into spaces (id, clock, live, draft) values ($1, $2, $3, $4)", [id, s.space!.clock, s.space!.live, s.space!.draft]);
      for (const [i, t] of TABLES.entries()) {
        await c.query(`insert into ${t} (space, ${cols[i]}) select $1, ${cols[i]} from json_populate_recordset(null::${t}, $2::json)${t === "journal" ? " order by seq" : ""}`, [id, JSON.stringify(s[t])]);
      }
      await c.query("update jobs set state = 'stopped' where space = $1 and state = 'running'", [id]);
      if (!(await c.query("select 1 from versions where space = $1 and version = $2", [id, s.space!.live])).rows[0]) throw refuse();
    });
  } catch (e) {
    if (e instanceof BadDefinition || (e as { code?: string }).code) throw refuse();
    throw e;
  }
  return id;
}

export async function view(db: Db, space: string) {
  const all = async (q: string) => (await db.query(q, [space])).rows;
  const [[own], versions, runs, journal, asks, plans, jobs, outside] = await Promise.all([
    all(`update spaces set seen = now() where id = $1 returning clock, live, draft, ${MARK} as mark`),
    all("select version, source from versions where space = $1 order by version"),
    all("select * from runs where space = $1 order by id"),
    all("select run, step, kind, state, input, output, tokens, by, at from journal where space = $1 and replaced_in is null order by seq"),
    all("select id, run, step, version, covers, state, replaced_by from asks where space = $1 order by id"),
    all("select version, run, outcome, state from plans where space = $1 and version = (select max(version) from plans where space = $1) order by run"),
    all("select version, state, workers from jobs where space = $1 order by version desc limit 1"),
    all("select key, run, tool, input, calls, at from outside where space = $1 order by at desc, run desc"),
  ]);
  const next = parse(own.draft);
  return {
    note: next.version === own.live + 1 ? next.note : "",
    clock: own.clock, live: own.live, draft: own.draft, mark: own.mark, outside, job: jobs[0] ?? null,
    model: process.env.LLM_GATEWAY_URL ? "connected" : "none",
    versions: versions.map((v) => ({ version: v.version, source: v.source, steps: parse(v.source).steps.map((x) => ({ id: x.id, kind: x.kind })) })),
    plan: plans.length ? { version: plans[0].version, runs: plans.map((p) => ({ run: p.run, state: p.state, ...p.outcome, journal: undefined })) } : null,
    runs: runs.map(({ space: _, ...r }) => ({ ...r, journal: journal.filter((e) => e.run === r.id), asks: asks.filter((a) => a.run === r.id) })),
  };
}


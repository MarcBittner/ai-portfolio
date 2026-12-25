import { fork } from "node:child_process";
import { existsSync } from "node:fs";
import { type Call, type Outcome, compare } from "./compare.js";
import { BadDefinition, parse } from "./definition.js";
import { openQuestion, passTime } from "./engine.js";
import { act } from "./outside.js";
import { read } from "./reader.js";
import { Conflict, type Db, lockRun, readJournal, sourceOf, tx, write } from "./store.js";

/** Replays every sleeping run against the new text and keeps the result. Nothing outside is touched. */
export async function check(db: Db, space: string, source: string, reader: Call = read): Promise<void> {
  const next = parse(source);
  const own = (await db.query("select live, clock from spaces where id = $1", [space])).rows[0];
  const live = parse(await sourceOf(db, space, own.live));
  if (next.version !== own.live + 1) throw new BadDefinition([{ line: null, text: `Version ${own.live} is live, so this has to be version ${own.live + 1}.` }]);
  if (next.workflow !== live.workflow) throw new BadDefinition([{ line: null, text: `This page holds the workflow ${live.workflow}. Keep that name.` }]);
  const { rows } = await db.query(
    "select r.*, a.covers from runs r left join asks a on a.space = r.space and a.run = r.id and a.state = 'open' where r.space = $1 and r.status = 'waiting' order by r.id",
    [space],
  );
  const olds = new Map([[own.live, live]]);
  for (const r of rows) if (!olds.has(r.version)) olds.set(r.version, parse(await sourceOf(db, space, r.version)));
  const outcomes = await Promise.all(
    rows.map(async (r) => compare(olds.get(r.version)!, next, { waiting: r.waiting, input: r.input, journal: await readJournal(db, space, r.id), asked: r.covers }, reader, own.clock)),
  );
  await tx(db, async (c) => {
    const now = (await c.query("select live from spaces where id = $1 for no key update", [space])).rows[0];
    if (now.live !== own.live) throw new Conflict(`Version ${now.live} went live meanwhile. Load the page again.`);
    if ((await c.query("select 1 from jobs where space = $1 and state <> 'done'", [space])).rows[0]) throw new Conflict("The last move is not finished yet. Finish it, then check.");
    await c.query("update spaces set draft = $2 where id = $1", [space, source]);
    await c.query("delete from plans where space = $1 and version = $2", [space, next.version]);
    for (const [i, r] of rows.entries()) await c.query("insert into plans (space, version, run, rev, outcome, state) values ($1, $2, $3, $4, $5, 'checked')", [space, next.version, r.id, r.rev, JSON.stringify(outcomes[i])]);
  });
}

/** Changes with the text and with every checked run, so a page can only ship what it shows. */
export const MARK = "md5(draft || coalesce((select string_agg(p.run || ':' || p.rev, ',' order by p.run) from plans p where p.space = spaces.id and p.version = spaces.live + 1), ''))";

/** After an answer, an event or a date, the check is made again if a next version is being prepared. */
export async function recheck(db: Db, space: string): Promise<void> {
  const own = (await db.query("select live, draft from spaces where id = $1", [space])).rows[0];
  if (parse(own.draft).version === own.live + 1) await check(db, space, own.draft);
}

/** Moves one run in one transaction, exactly as it was checked. `die` is called where a crash hurts most. */
export async function move(db: Db, space: string, version: number, run: number, die?: () => void): Promise<void> {
  // Written down before anything goes out: from here on the run takes no answer and no date until its move is finished.
  await tx(db, async (c) => {
    const plan = (await c.query("select rev from plans where space = $1 and version = $2 and run = $3 and state = 'checked' and json_array_length(outcome->'effects') > 0 for update", [space, version, run])).rows[0];
    if (plan && (await lockRun(c, space, run)).rev === plan.rev) await c.query("update plans set state = 'started' where space = $1 and version = $2 and run = $3", [space, version, run]);
  });
  await tx(db, async (c) => {
    const plan = (await c.query("select * from plans where space = $1 and version = $2 and run = $3 and state in ('checked', 'started') for update", [space, version, run])).rows[0];
    if (!plan) return;
    const outcome = plan.outcome as Outcome;
    const r = await lockRun(c, space, run);
    const finish = (state: string) => c.query("update plans set state = $4 where space = $1 and version = $2 and run = $3", [space, version, run, state]);
    if (r.rev !== plan.rev) return void (await finish("changed"));
    if (outcome.verdict === "stays") return void (await finish("stayed"));
    const at = (await c.query("select clock from spaces where id = $1", [space])).rows[0].clock;
    for (const e of outcome.effects) {
      const output = await act(db, space, run, e.tool, e.input, at);
      outcome.journal.find((j) => j.step === e.step)!.output = output;
    }
    die?.();
    await c.query("update journal set replaced_in = $3 where space = $1 and run = $2 and replaced_in is null", [space, run, version]);
    for (const e of outcome.journal) await write(c, space, run, e);
    if (outcome.verdict === "ask" || !outcome.asks) await c.query("update runs set version = $3, waiting = $4, until = $5, rev = rev + 1 where space = $1 and id = $2", [space, run, version, outcome.waiting, outcome.until]);
    else await c.query("update runs set version = $3, waiting = $4, rev = rev + 1 where space = $1 and id = $2", [space, run, version, outcome.waiting]);
    if (outcome.verdict === "ask") {
      const old = await c.query("update asks set state = 'replaced' where space = $1 and run = $2 and (state = 'open' or step = $3 and state = 'yes') returning id", [space, run, r.waiting]);
      const back = await c.query("update asks set state = 'replaced' where space = $1 and run = $2 and state = 'yes' and not exists (select 1 from journal j where j.space = $1 and j.run = $2 and j.replaced_in is null and j.kind = 'approval' and (j.output->>'ask')::int = asks.id) returning id", [space, run]);
      const id = await openQuestion(c, space, run, outcome.waiting, version, outcome.asks!);
      await c.query("update asks set replaced_by = $3 where space = $1 and id = any($2)", [space, [...old.rows, ...back.rows].map((x) => x.id), id]);
    } else if (outcome.asks) {
      await c.query("update asks set step = $3, version = $4, covers = $5 where space = $1 and run = $2 and state = 'open'", [space, run, outcome.waiting, version, JSON.stringify(outcome.asks)]);
    }
    await finish("moved");
  });
}

/** What a worker process does: take the runs that are left, one by one. */
export async function work(db: Db, space: string, version: number, die: boolean): Promise<void> {
  const { rows } = await db.query("select run, state, json_array_length(outcome->'effects') as effects from plans where space = $1 and version = $2 order by run", [space, version]);
  const middle = Math.floor(rows.length / 2);
  const acting = rows.filter((r, i) => r.effects > 0 && i >= middle).map((r) => r.run)[0] ?? rows.filter((r) => r.effects > 0).at(-1)?.run ?? rows[middle]?.run;
  for (const r of rows) {
    if (r.state === "checked" || r.state === "started") await move(db, space, version, r.run, die && r.run === acting ? () => process.kill(process.pid, "SIGKILL") : undefined);
  }
  await db.query("update jobs set state = 'done' where space = $1 and version = $2", [space, version]);
  const { clock } = (await db.query("select clock from spaces where id = $1", [space])).rows[0];
  await passTime(db, space, clock);
}

const WORKER = new URL(import.meta.url.endsWith(".ts") ? "../dist/server/worker.js" : "./worker.js", import.meta.url);
let busy = 0;

/** A worker is a process of its own. When it dies, whatever its open transaction held is rolled back by the database. */
async function runWorker(db: Db, space: string, version: number, die: boolean): Promise<void> {
  let mine = false;
  try {
    if (!existsSync(WORKER)) throw new Error("The worker is not built. Run npm run build first.");
    for (let i = 0; busy >= 2; i++) {
      if (i > 150) throw new Conflict("Too many moves at once. The version is live, and the runs wait for a worker. Start one in a moment.");
      await new Promise((r) => setTimeout(r, 100));
    }
    busy++;
    mine = true;
    await db.query("update jobs set workers = workers + 1 where space = $1 and version = $2", [space, version]);
    const child = fork(WORKER, [space, String(version), die ? "die" : ""], { execArgv: ["--max-old-space-size=48"], timeout: 40_000, killSignal: "SIGKILL" });
    await new Promise<void>((done) => child.once("exit", () => done()).once("error", () => done()));
  } finally {
    if (mine) busy--;
    await db.query("update jobs set state = 'stopped' where space = $1 and version = $2 and state = 'running'", [space, version]);
  }
}

export async function ship(db: Db, space: string, mark: string, die: boolean): Promise<void> {
  const version = await tx(db, async (c) => {
    const own = (await c.query(`select live, draft, ${MARK} as mark from spaces where id = $1 for no key update`, [space])).rows[0];
    const next = parse(own.draft).version;
    if (next !== own.live + 1) throw new Conflict(`Version ${own.live} is already live.`);
    if (own.mark !== mark) throw new Conflict("The definition or a run changed since this page was loaded, maybe in another tab. The page now shows the new state. Look at it, then press again.");
    if ((await c.query("select 1 from jobs where space = $1 and state <> 'done'", [space])).rows[0]) throw new Conflict("The last move is not finished yet.");
    await c.query("insert into versions values ($1, $2, $3)", [space, next, own.draft]);
    await c.query("update spaces set live = $2 where id = $1", [space, next]);
    await c.query("insert into jobs (space, version, state) values ($1, $2, 'running')", [space, next]);
    return next;
  });
  await runWorker(db, space, version, die);
}

export async function resume(db: Db, space: string): Promise<void> {
  const { rows } = await db.query("update jobs set state = 'running' where space = $1 and state = 'stopped' returning version", [space]);
  if (!rows[0]) throw new Conflict("No move is waiting for a worker.");
  await runWorker(db, space, rows[0].version, false);
}

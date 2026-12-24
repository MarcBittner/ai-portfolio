import type { Client, Db } from './db';
import { holds, parse, same, stepInput, type Context, type Definition, type Step } from './definition';
import type { Writer } from './model';
import { TOOLS, type Fields } from './tools';

export interface RunRow {
  ws: string; id: string; workflow: string; version: number; event: Fields; status: string; error: string | null;
  lease_by: string | null; turn: number; kill_next: boolean;
}
export class LostLease extends Error {}
export interface Deps { write: Writer; die?: () => never }

const LEASE = "30 seconds";

export async function claim(db: Client, worker: string): Promise<RunRow | undefined> {
  const { rows } = await db.query(
    `update runs set status = 'running', lease_by = $1, lease_until = now() + interval '${LEASE}', turn = turn + 1
     where (ws, id) in (select ws, id from runs where status = 'queued' or (status = 'running' and lease_until < now())
                        order by n limit 1 for update skip locked) returning *`, [worker]);
  return rows[0];
}

export async function release(db: Client, worker: string): Promise<void> {
  const { rows } = await db.query(
    `update runs set status = 'queued', lease_by = null, lease_until = null where lease_by = $1 and status = 'running' returning ws, id`, [worker]);
  for (const r of rows) await note(db, r.ws, r.id, `Worker ${worker} died. The run goes back in the queue.`, 'bad');
}

export async function note(db: Client, ws: string, run: string, text: string, tone = 'info') {
  await db.query('insert into log (ws, run, text, tone) values ($1, $2, $3, $4)', [ws, run, text, tone]);
}

export async function sourceOf(db: Client, ws: string, workflow: string, version: number): Promise<string> {
  const { rows } = await db.query('select source from versions where ws = $1 and workflow = $2 and version = $3', [ws, workflow, version]);
  return rows[0].source;
}

/** Only the worker that holds the run may change it. A worker that woke up late gets LostLease. */
async function own<T>(db: Db, run: RunRow, f: (c: Client) => Promise<T>): Promise<T> {
  return db.tx(async (c) => {
    const { rowCount } = await c.query(
      `update runs set lease_until = now() + interval '${LEASE}' where ws = $1 and id = $2 and lease_by = $3 and turn = $4 and status = 'running'`,
      [run.ws, run.id, run.lease_by, run.turn]);
    if (!rowCount) throw new LostLease();
    return f(c);
  });
}

async function save(c: Client, run: RunRow, step: Step, effect: string, input: Fields, output: Fields, extra: { note?: string; in?: number; out?: number; cost?: number } = {}) {
  await c.query(
    `insert into journal (ws, run, step, kind, tool, effect, input, output, version, worker, note, tokens_in, tokens_out, cost)
     values ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14)`,
    [run.ws, run.id, step.id, step.kind, step.tool ?? null, effect, input, output, run.version, run.lease_by, extra.note ?? null, extra.in ?? 0, extra.out ?? 0, extra.cost ?? 0]);
}

/** A guarded call needs an approved question with exactly this call in it, whatever the plan said. */
function covered(def: Definition, step: Step, input: Fields, ctx: Context, answers: Map<string, Fields>): boolean {
  const asks = def.steps.filter((a) => a.kind === 'approval' && a.for === step.id && holds(a.if, ctx));
  if (!asks.length) return !TOOLS[step.tool!].guarded;
  return asks.every((a) => same(answers.get(a.id)?.action, { step: step.id, tool: step.tool, input }));
}

/** The outside system: the same key twice gives the first result and sends nothing. */
async function send(db: Db, run: RunRow, step: Step, input: Fields): Promise<{ ref: string; repeated: boolean }> {
  const { rows } = await db.query(
    `insert into ledger (ws, run, key, tool, input) values ($1,$2,$3,$4,$5)
     on conflict (ws, key) do update set calls = ledger.calls + 1 returning n, calls`,
    [run.ws, run.id, `${run.id}/${step.id}`, step.tool, input]);
  return { ref: `${step.tool!.split('.')[0]}-${rows[0].n}`, repeated: rows[0].calls > 1 };
}

/** Takes a claimed run as far as it goes: to a question, to the end, or to a failure. */
export async function advance(db: Db, run: RunRow, deps: Deps): Promise<void> {
  const finish = (status: string, error: string | null, text: string, tone: string) => own(db, run, async (c) => {
    await c.query('update runs set status = $3, error = $4, lease_by = null, lease_until = null, kill_next = false where ws = $1 and id = $2', [run.ws, run.id, status, error]);
    await note(c, run.ws, run.id, text, tone);
  });
  /** The worst moment: the step has happened, and nobody has written that down yet. */
  const dieIfTold = async () => {
    if (!run.kill_next || !deps.die) return;
    await db.query('update runs set kill_next = false where ws = $1 and id = $2', [run.ws, run.id]);
    deps.die();
  };
  try {
    const def = parse(await sourceOf(db, run.ws, run.workflow, run.version));
    const { rows } = await db.query('select step, kind, input, output from journal where ws = $1 and run = $2 and not void', [run.ws, run.id]);
    const ctx: Context = { event: run.event, ...Object.fromEntries(rows.map((r) => [r.step, r.output])) };
    const answers = new Map<string, Fields>(rows.filter((r) => r.kind === 'approval').map((r) => [r.step, r.input]));
    const done = new Set(rows.map((r) => r.step));

    for (const step of def.steps) {
      if (done.has(step.id) || !holds(step.if, ctx)) continue;
      const input = stepInput(def, step, ctx);
      if (step.kind === 'approval') {
        await dieIfTold();
        await own(db, run, async (c) => {
          await c.query('insert into cards (ws, run, step, question, version) values ($1,$2,$3,$4,$5)', [run.ws, run.id, step.id, input, run.version]);
          await c.query("update runs set status = 'waiting', lease_by = null, lease_until = null, kill_next = false where ws = $1 and id = $2", [run.ws, run.id]);
        });
        return;
      }
      if (step.kind === 'model') {
        const w = await deps.write(input);
        ctx[step.id] = { text: w.text };
        await dieIfTold();
        const cost = (w.tokensIn * def.price.in + w.tokensOut * def.price.out) / 1e6;
        await own(db, run, (c) => save(c, run, step, 'read', input, ctx[step.id], { note: w.note, in: w.tokensIn, out: w.tokensOut, cost }));
        continue;
      }
      const tool = TOOLS[step.tool!];
      if (tool.effect === 'read') {
        ctx[step.id] = tool.run(input);
        await dieIfTold();
        await own(db, run, (c) => save(c, run, step, 'read', input, ctx[step.id]));
        continue;
      }
      if (!covered(def, step, input, ctx, answers)) throw new Error(`${step.id} was stopped: nobody approved exactly this ${step.tool} call.`);
      await own(db, run, async () => undefined);
      const sent = await send(db, run, step, input);
      await dieIfTold();
      ctx[step.id] = { ref: sent.ref };
      await own(db, run, (c) => save(c, run, step, 'write', input, ctx[step.id], {
        note: sent.repeated ? `Already sent before the worker died. The key ${run.id}/${step.id} returned the first result, nothing was sent twice.` : `Sent once, under the key ${run.id}/${step.id}.`,
      }));
    }
    await finish('done', null, 'The run is finished.', 'good');
  } catch (e) {
    if (e instanceof LostLease) return;
    const code = (e as { code?: string }).code;
    // 23503: the workspace was reset while this run was moving.
    if (code === '23503') return;
    if (code) throw e;
    const text = e instanceof Error ? e.message : String(e);
    await finish('failed', text, text, 'bad').catch((x) => { if (!(x instanceof LostLease)) throw x; });
  }
}

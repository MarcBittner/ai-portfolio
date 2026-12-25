import { type Call, type Covers, applies, coversOf, inputOf, outputs } from "./compare.js";
import { type Definition, parse } from "./definition.js";
import { act } from "./outside.js";
import { read } from "./reader.js";
import { type Dict, Missing, canonical, fill, lookUp, same } from "./resolve.js";
import { Conflict, type Db, NotFound, type Run, type Tx, lockRun, readJournal, sourceOf, tx, write } from "./store.js";

const clockOf = async (c: Tx, space: string): Promise<string> => (await c.query("select clock from spaces where id = $1", [space])).rows[0].clock;

export async function openQuestion(c: Tx, space: string, run: number, step: string, version: number, covers: Covers): Promise<number> {
  // The space row serialises the numbering between runs that ask at the same moment.
  await c.query("select 1 from spaces where id = $1 for no key update", [space]);
  const { rows } = await c.query(
    "insert into asks (space, id, run, step, version, covers, state) select $1, coalesce(max(id), 500) + 1, $2, $3, $4, $5, 'open' from asks where space = $1 returning id",
    [space, run, step, version, JSON.stringify(covers)],
  );
  return rows[0].id;
}

/** Runs one step in one transaction. Returns whether there is more to do. */
async function oneStep(db: Db, space: string, id: number, defs: Map<number, Definition>, reader: Call): Promise<boolean> {
  return tx(db, async (c) => {
    const run = await lockRun(c, space, id);
    if (run.status !== "running") return false;
    if (!defs.has(run.version)) defs.set(run.version, parse(await sourceOf(c, space, run.version)));
    const def = defs.get(run.version)!;
    const journal = await readJournal(c, space, id);
    const at = def.steps.findIndex((s) => !journal.some((e) => e.step === s.id));
    const set = (status: Run["status"], waiting: string | null = null, until: string | null = null, note: string | null = null) =>
      c.query("update runs set status = $3, waiting = $4, until = $5, note = $6, rev = rev + 1 where space = $1 and id = $2", [space, id, status, waiting, until, note]);
    if (at < 0) {
      await set("done");
      return false;
    }
    const step = def.steps[at];
    const known = outputs(run.input, journal);
    const now = await clockOf(c, space);
    const base = { step: step.id, kind: step.kind, state: "done" as const, tokens: 0, by: "", at: now };
    try {
      if (!applies(step, known)) {
        await write(c, space, id, { ...base, state: "skipped", input: null, output: {} });
        return true;
      }
      const input = step.kind === "approval" ? null : inputOf(step, known);
      if (step.kind === "approval") {
        await openQuestion(c, space, id, step.id, run.version, coversOf(def, at, known));
        await set("waiting", step.id);
        return false;
      }
      if (step.kind === "wait") {
        const until = new Date(String((input as Dict).until));
        if (Number.isNaN(until.getTime())) throw new Error(`"${(input as Dict).until}" is not a date.`);
        if (until.toISOString() > now) {
          await set("waiting", step.id, until.toISOString());
          return false;
        }
        await write(c, space, id, { ...base, input, output: {} });
        return true;
      }
      if (step.kind === "effect") {
        await write(c, space, id, { ...base, input, output: await act(db, space, id, step.tool!, input as Dict, now) });
        return true;
      }
      const got = await reader(step, input as Dict);
      await write(c, space, id, { ...base, input, ...got });
      return true;
    } catch (e) {
      if ((e as { code?: string }).code) throw e;
      await set("stuck", step.id, null, e instanceof Missing ? `${step.id} needs ${e.path}, which has no value.` : (e as Error).message);
      return false;
    }
  });
}

export async function advance(db: Db, space: string, run: number, reader = read): Promise<void> {
  const defs = new Map<number, Definition>();
  for (let i = 0; i < 60; i++) if (!(await oneStep(db, space, run, defs, reader))) return;
}

/** The trigger layer: the first trigger whose source and conditions fit starts a run. */
export function match(def: Definition, source: string, event: Dict): Dict {
  const reasons: string[] = [];
  for (const t of def.triggers) {
    if (t.on !== source) continue;
    const off = Object.entries(t.where).find(([k, v]) => !same(lookUp(k, event), v));
    if (off) {
      reasons.push(`${off[0]} is ${canonical(lookUp(off[0], event))}, not ${canonical(off[1])}`);
      continue;
    }
    try {
      return fill(t.input, { event });
    } catch (e) {
      if (!(e instanceof Missing)) throw e;
      reasons.push(`the event has no ${e.path.replace(/^event\./, "")}`);
    }
  }
  throw new NotFound(reasons.length ? `No run started: ${reasons.join("; ")}.` : `No run started: no trigger listens to ${source}.`);
}

export async function start(db: Db, space: string, source: string, event: Dict, reader = read): Promise<{ run: number; known: boolean }> {
  const started = await tx(db, async (c) => {
    const { live } = (await c.query("select live from spaces where id = $1 for no key update", [space])).rows[0];
    const input = match(parse(await sourceOf(c, space, live)), source, event);
    // Services send an event again when they saw no answer. The same id does not start a second run.
    const twin = event.id !== undefined && (await c.query("select id from runs where space = $1 and source = $2 and event->>'id' = $3", [space, source, String(event.id)])).rows[0];
    if (twin) return { run: twin.id as number, known: true };
    const { rows } = await c.query("select coalesce(max(id), 1040) + 1 as id, count(*)::int as n from runs where space = $1", [space]);
    if (rows[0].n >= 40) throw new Conflict("This page keeps at most 40 runs. Reset the sample data to go on.");
    await c.query("insert into runs (space, id, version, status, source, event, input) values ($1, $2, $3, 'running', $4, $5, $6)", [space, rows[0].id, live, source, JSON.stringify(event), JSON.stringify(input)]);
    return { run: rows[0].id as number, known: false };
  });
  if (!started.known) await advance(db, space, started.run, reader);
  return started;
}

export async function answer(db: Db, space: string, ask: number, yes: boolean): Promise<void> {
  const run = await tx(db, async (c) => {
    const first = (await c.query("select run from asks where space = $1 and id = $2", [space, ask])).rows[0];
    if (!first) throw new NotFound(`There is no question ${ask}.`);
    const r = await lockRun(c, space, first.run);
    const q = (await c.query("select * from asks where space = $1 and id = $2", [space, ask])).rows[0];
    if (q.state === "replaced") throw new Conflict(`Refused. Question ${ask} was replaced by question ${q.replaced_by}, because version ${r.version} would do something else. Nothing was sent.`);
    if (q.state !== "open") throw new Conflict(`Question ${ask} already has its answer: ${q.state}.`);
    await c.query("update asks set state = $3 where space = $1 and id = $2", [space, ask, yes ? "yes" : "no"]);
    if (yes) {
      await write(c, space, r.id, { step: q.step, kind: "approval", state: "done", input: q.covers, output: { answer: "yes", ask }, tokens: 0, by: q.covers.to, at: await clockOf(c, space) });
      await c.query("update runs set status = 'running', waiting = null, rev = rev + 1 where space = $1 and id = $2", [space, r.id]);
    } else await c.query("update runs set status = 'refused', waiting = null, note = $3, rev = rev + 1 where space = $1 and id = $2", [space, r.id, `${q.covers.to} said no.`]);
    return r.id;
  });
  await advance(db, space, run);
}

/** Moves the clock of this space on, and wakes every run whose date has come. */
export async function passTime(db: Db, space: string, to: string): Promise<number> {
  await db.query("update spaces set clock = greatest(clock, $2) where id = $1", [space, to]);
  const { rows } = await db.query(
    "update runs set status = 'running', waiting = null, until = null, rev = rev + 1 where space = $1 and status = 'waiting' and until <= (select clock from spaces where id = $1) returning id",
    [space],
  );
  for (const r of rows) await advance(db, space, r.id);
  return rows.length;
}

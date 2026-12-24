import { createHash } from 'node:crypto';
import { inside, type Client, type Db } from './db';
import { canonical, lookup, parse, same, DefinitionError, type Definition } from './definition';
import { advance, note, type RunRow } from './engine';
import { sampleWriter } from './model';
import { compareOptions, planRun, show, type ParkedRun, type Plan } from './plan';
import { SAMPLES } from './samples';
import type { Fields } from './tools';

export class Refused extends Error {
  constructor(public status: 404 | 409 | 422, message: string, public problems: string[] = []) { super(message); }
}
const MAX_WORKSPACES = 200, MAX_RUNS = 60, MAX_VERSIONS = 40;

export class Store {
  constructor(private db: Db, private poke: () => void = () => undefined) {}

  async ensure(ws: string) {
    const { rowCount } = await this.db.query('update workspaces set seen = now() where ws = $1', [ws]);
    if (!rowCount) await this.db.tx((c) => this.seed(c, ws));
  }

  async reset(ws: string) {
    await this.db.tx(async (c) => {
      await c.query('select pg_advisory_xact_lock(hashtext($1))', [ws]);
      await c.query('delete from workspaces where ws = $1', [ws]);
      await this.seed(c, ws);
    });
  }

  private async seed(c: Client, ws: string) {
    await c.query('select pg_advisory_xact_lock(hashtext($1))', [ws]);
    const made = await c.query('insert into workspaces (ws) values ($1) on conflict do nothing', [ws]);
    if (!made.rowCount) return;
    await c.query('delete from workspaces where ws in (select ws from workspaces where ws <> $1 order by seen desc offset $2 for update skip locked)', [ws, MAX_WORKSPACES - 1]);
    const db = inside(c);
    for (const w of SAMPLES) {
      await c.query('insert into versions values ($1, $2, $3, $4)', [ws, w.name, w.version, w.source]);
      const def = parse(w.source);
      for (const [i, event] of w.events.entries()) {
        const id = `${def.prefix}-${101 + i}`;
        await this.insertRun(c, ws, id, w.name, w.version, event, def);
        await this.drive(db, ws, id);
        const { rows: [card] } = await c.query("select id, question from cards where ws = $1 and run = $2 and status = 'open'", [ws, id]);
        if (Number(card.question.action.input.amount) > 200) {
          await this.answer(c, ws, card.id, true, 'support lead');
          await this.drive(db, ws, id);
        }
        await c.query("update cards set asked = now() - $3 * interval '1 hour' where ws = $1 and run = $2", [ws, id, 29 - 4 * i]);
      }
    }
  }

  private async drive(db: Db, ws: string, id: string) {
    const { rows } = await db.query("update runs set status = 'running', lease_by = 'sample', lease_until = now() + interval '1 minute', turn = turn + 1 where ws = $1 and id = $2 returning *", [ws, id]);
    await advance(db, rows[0], { write: sampleWriter });
  }

  private async insertRun(c: Client, ws: string, id: string, workflow: string, version: number, event: Fields, def: Definition) {
    const key = String(lookup(def.trigger.key, event));
    const { rowCount } = await c.query(
      'insert into runs (ws, id, workflow, version, event, event_key) values ($1,$2,$3,$4,$5,$6) on conflict (ws, workflow, event_key) do nothing', [ws, id, workflow, version, event, key]);
    if (rowCount) await note(c, ws, id, `Started by ${def.trigger.source} ${def.trigger.event}, ${def.trigger.key} ${key}.`);
    return Boolean(rowCount);
  }

  private async live(c: Client, ws: string, workflow: string): Promise<{ version: number; source: string }> {
    const { rows } = await c.query('select version, source from versions where ws = $1 and workflow = $2 order by version desc limit 1', [ws, workflow]);
    if (!rows[0]) throw new Refused(404, 'There is no such workflow.');
    return rows[0];
  }

  async state(ws: string) {
    const [versions, runs, ledger] = await Promise.all([
      this.db.query('select distinct on (workflow) workflow, version, source from versions where ws = $1 order by workflow, version desc', [ws]),
      this.db.query(
        `select r.id, r.workflow, r.version, r.status, r.error, r.event, c.id as card, c.step, c.question,
                extract(epoch from now() - c.asked)::int as waited,
                coalesce((select sum(cost) from journal j where j.ws = r.ws and j.run = r.id), 0)::float as cost
         from runs r left join cards c on c.ws = r.ws and c.run = r.id and c.status = 'open' where r.ws = $1 order by r.n`, [ws]),
      this.db.query('select run, key, tool, input, calls from ledger where ws = $1 order by n', [ws]),
    ]);
    return {
      model: Boolean(process.env.LLM_GATEWAY_URL),
      workflows: SAMPLES.map((s) => {
        const v = versions.rows.find((x) => x.workflow === s.name)!;
        return {
          name: s.name, version: v.version, source: v.source, trigger: parse(v.source).trigger,
          drafts: s.drafts,
          runs: runs.rows.filter((r) => r.workflow === s.name).map((r) => ({ ...r, sent: ledger.rows.filter((l) => l.run === r.id) })),
        };
      }),
    };
  }

  async run(ws: string, id: string) {
    const { rows: [run] } = await this.db.query('select id, workflow, version, status, error, event from runs where ws = $1 and id = $2', [ws, id]);
    if (!run) throw new Refused(404, `There is no run ${id.slice(0, 40)}.`);
    const [steps, log, cards, sent] = await Promise.all([
      this.db.query('select n, step, kind, tool, effect, input, output, version, worker, note, tokens_in, tokens_out, cost::float, void from journal where ws = $1 and run = $2', [ws, id]),
      this.db.query('select n, text, tone from log where ws = $1 and run = $2', [ws, id]),
      this.db.query('select id, step, question, version, status, extract(epoch from now() - asked)::int as waited from cards where ws = $1 and run = $2 order by id', [ws, id]),
      this.db.query('select key, tool, input, calls from ledger where ws = $1 and run = $2 order by n', [ws, id]),
    ]);
    return {
      ...run, cards: cards.rows, sent: sent.rows,
      trace: [...steps.rows.map((s) => ({ ...s, type: 'step' })), ...log.rows.map((l) => ({ ...l, type: 'note' }))].sort((a, b) => a.n - b.n),
    };
  }

  private async parked(c: Client, ws: string, workflow: string, lock: boolean): Promise<(ParkedRun & { card: number; version: number })[]> {
    // The run rows are locked first and read again, so an answer that arrives now waits for the deploy, or the deploy sees it.
    if (lock) await c.query("select 1 from runs where ws = $1 and workflow = $2 and status = 'waiting' order by n for update", [ws, workflow]);
    const { rows: runs } = await c.query(
      `select r.id, r.event, r.version, c.id as card, c.step, c.question from runs r
       join cards c on c.ws = r.ws and c.run = r.id and c.status = 'open' where r.ws = $1 and r.workflow = $2 and r.status = 'waiting' order by r.n`, [ws, workflow]);
    const { rows: entries } = await c.query('select run, step, kind, tool, effect, input, output, cost::float from journal where ws = $1 and not void order by n', [ws]);
    return runs.map((r) => ({
      id: r.id, event: r.event, version: r.version, card: r.card, parked: { step: r.step, input: r.question },
      journal: entries.filter((e) => e.run === r.id).map((e) => ({ ...e, tool: e.tool ?? undefined })),
    }));
  }

  private read(source: unknown, workflow: string): Definition {
    let def: Definition;
    try { def = parse(typeof source === 'string' ? source : ''); } catch (e) {
      if (e instanceof DefinitionError) throw new Refused(422, 'This workflow cannot be deployed yet.', e.problems);
      throw e;
    }
    if (def.workflow !== workflow) throw new Refused(422, 'This workflow cannot be deployed yet.', [`The first line must stay "workflow: ${workflow}".`]);
    return def;
  }

  private async plan(c: Client, ws: string, workflow: string, source: unknown, lock = false) {
    const def = this.read(source, workflow);
    const live = await this.live(c, ws, workflow);
    if (same(parse(live.source), def) && lock) throw new Refused(409, `This is already live as version ${live.version}. Nothing was deployed twice.`);
    if (same(parse(live.source), def)) throw new Refused(422, `This is the same as version ${live.version}. Change something first.`);
    const runs = await this.parked(c, ws, workflow, lock);
    const plans = runs.map((r) => planRun(r, def));
    const token = createHash('sha256').update(canonical([live.version, source, runs.map((r) => r.card), plans])).digest('hex').slice(0, 24);
    return { live, runs, plans, token, def };
  }

  async check(ws: string, workflow: string, source: unknown) {
    const { live, runs, plans, token, def } = await this.plan(this.db, ws, workflow, source);
    return { version: live.version + 1, token, plans, options: compareOptions(runs, def, plans) };
  }

  async deploy(ws: string, workflow: string, source: unknown, token: unknown, keep: unknown) {
    const held = new Set(Array.isArray(keep) ? keep.map(String) : []);
    const out = await this.db.tx(async (c) => {
      await c.query('select pg_advisory_xact_lock(hashtext($1))', [`${ws}/${workflow}`]);
      const { live, plans, runs, token: now } = await this.plan(c, ws, workflow, source, true);
      if (now !== token) throw new Refused(409, 'A run moved on or another version went live since you checked. Nothing was deployed. Check again.');
      if (live.version >= MAX_VERSIONS) throw new Refused(422, 'This sample workspace is full. Press Reset sample data.');
      const version = live.version + 1;
      await c.query('insert into versions values ($1, $2, $3, $4)', [ws, workflow, version, source]);
      const count = { moves: 0, asks_again: 0, stays: 0 };
      for (const [i, p] of plans.entries()) {
        if (p.verdict === 'stays' || held.has(p.run)) {
          count.stays += 1;
          const why = p.verdict === 'stays' ? p.reasons[0] : 'It was kept back by hand.';
          await note(c, ws, p.run, `Version ${version} went live. This run finishes on version ${runs[i].version}. ${why}`);
          continue;
        }
        count[p.verdict] += 1;
        await this.move(c, ws, p, version, runs[i].card);
      }
      return { version, ...count };
    });
    this.poke();
    return out;
  }

  private async move(c: Client, ws: string, p: Plan, version: number, card: number) {
    if (p.drop.length) await c.query('update journal set void = true where ws = $1 and run = $2 and step = any($3) and not void', [ws, p.run, p.drop]);
    if (p.verdict === 'moves') {
      await c.query('update runs set version = $3 where ws = $1 and id = $2', [ws, p.run, version]);
      await note(c, ws, p.run, `Moved to version ${version}. The question stays open.`, 'good');
      return;
    }
    await c.query("update cards set status = 'replaced' where id = $1", [card]);
    await c.query("update runs set version = $3, status = 'queued' where ws = $1 and id = $2", [ws, p.run, version]);
    await note(c, ws, p.run, `Moved to version ${version}. The question was withdrawn, and the run goes back to ${p.backTo}. ${p.reasons[0]}`, 'warn');
  }

  private async answer(c: Client, ws: string, cardId: number, yes: boolean, by: string, killWorker = false) {
    const { rows: [found] } = await c.query('select run from cards where ws = $1 and id = $2', [ws, cardId]);
    if (!found) throw new Refused(404, 'This question no longer exists. The sample data was reset.');
    const { rows: [run] } = await c.query('select * from runs where ws = $1 and id = $2 for update', [ws, found.run]) as { rows: RunRow[] };
    const { rows: [card] } = await c.query('select * from cards where id = $1', [cardId]);
    if (card.status === 'replaced') {
      const { rows: [next] } = await c.query("select question from cards where ws = $1 and run = $2 and status <> 'replaced' order by id desc limit 1", [ws, run.id]);
      const say = (q: { action: { step: string; tool: string; input: Fields } }) =>
        `${q.action.step} ${Object.entries(q.action.input).map(([k, v]) => show(q.action.tool, k, v)).join(', ')}`;
      throw new Refused(409, `Refused. This message asked about "${say(card.question)}" on version ${card.version}. ${next ? `The question is now "${say(next.question)}".` : 'A new question is on its way.'} Nothing was sent.`);
    }
    if (card.status !== 'open') throw new Refused(409, `This question is already ${card.status}. Nothing was sent twice.`);
    await c.query('update cards set status = $2 where id = $1', [cardId, yes ? 'approved' : 'declined']);
    await c.query(
      `insert into journal (ws, run, step, kind, effect, input, output, version, worker, note) values ($1,$2,$3,'approval','read',$4,$5,$6,$7,$8)`,
      [ws, run.id, card.step, card.question, { decision: yes ? 'approved' : 'declined' }, run.version, by, `${yes ? 'Approved' : 'Declined'} by ${by}.`]);
    if (!yes) {
      await c.query("update runs set status = 'declined' where ws = $1 and id = $2", [ws, run.id]);
      await note(c, ws, run.id, 'The run ends here. Steps after the question do not run.');
      return;
    }
    await c.query("update runs set status = 'queued', kill_next = $3 where ws = $1 and id = $2", [ws, run.id, killWorker]);
  }

  async decide(ws: string, cardId: unknown, yes: unknown, killWorker: unknown) {
    const id = Number(cardId);
    if (!Number.isSafeInteger(id) || typeof yes !== 'boolean') throw new Refused(422, 'Send approve as true or false for a question.');
    await this.db.tx((c) => this.answer(c, ws, id, yes, 'you', killWorker === true));
    this.poke();
    return { ok: true };
  }

  async event(ws: string, body: Fields) {
    const { source, event, payload } = body ?? {};
    if (typeof source !== 'string' || typeof event !== 'string' || typeof payload !== 'object' || payload === null || Array.isArray(payload)) {
      throw new Refused(422, 'An event needs a source, an event name and a payload with fields.');
    }
    const p = payload as Fields;
    const out = await this.db.tx(async (c) => {
      await c.query('select pg_advisory_xact_lock(hashtext($1))', [ws]);
      for (const s of SAMPLES) {
        const live = await this.live(c, ws, s.name);
        const def = parse(live.source);
        const t = def.trigger;
        if (t.source !== source || t.event !== event || !Object.entries(t.when).every(([k, v]) => same(p[k], v))) continue;
        let key: string;
        try { key = String(lookup(t.key, p)); } catch { throw new Refused(422, `${s.name} listens to this event, but the payload has no ${t.key}.`); }
        if (key.length > 80) throw new Refused(422, `${t.key} is too long.`);
        const { rows: [seen] } = await c.query('select id from runs where ws = $1 and workflow = $2 and event_key = $3', [ws, s.name, key]);
        if (seen) return { run: seen.id, workflow: s.name, duplicate: true, message: `Already seen. ${t.key} ${key} started ${seen.id}, so no second run was made.` };
        const { rows: [{ n }] } = await c.query('select count(*) as n from runs where ws = $1 and workflow = $2', [ws, s.name]);
        if (n >= MAX_RUNS) throw new Refused(422, 'This sample workspace is full. Press Reset sample data.');
        const { rows: [{ last }] } = await c.query("select coalesce(max(split_part(id, '-', 2)::int), 100) as last from runs where ws = $1 and split_part(id, '-', 1) = $2", [ws, def.prefix]);
        const id = `${def.prefix}-${last + 1}`;
        await this.insertRun(c, ws, id, s.name, live.version, p, def);
        return { run: id, workflow: s.name, duplicate: false, message: `${s.name} version ${live.version} started ${id}.` };
      }
      throw new Refused(422, `No workflow listens to ${source} ${event} with these fields.`);
    });
    this.poke();
    return out;
  }
}

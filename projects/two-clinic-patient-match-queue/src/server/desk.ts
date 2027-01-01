import { randomBytes } from 'node:crypto';
import { readFileSync } from 'node:fs';
import type { Queue } from 'bullmq';
import type { Mapping } from '../mappings/index.js';
import { compare, LOOSENINGS, wouldMerge, type LoosenId } from '../match/rules.js';
import type { PatientRecord } from '../match/types.js';
import { candidates } from './chart.js';
import { trace, transaction, type Db, type Tx } from './db.js';
import { delayAfter, TRIES, type JobData } from './queue.js';

const read = (name: string) => JSON.parse(readFileSync(new URL(`../../data/${name}.json`, import.meta.url), 'utf8'));
const stamp = (raw: any): string => raw.timestamp ?? raw.at;
const morningRun: { from: string; raw: any }[] = [
  ...read('northside').map((raw: any) => ({ from: 'northside', raw })),
  ...read('riverbend').map((raw: any) => ({ from: 'riverbend', raw })),
].sort((a, b) => stamp(a.raw).localeCompare(stamp(b.raw)));
const later: { from: string; raw: any }[] = read('later');
const samePerson = new Set<string>(read('truth').samePerson.flatMap(([a, b]: string[]) => [`${a}+${b}`, `${b}+${a}`]));

export class Refused extends Error {
  constructor(message: string, readonly status = 409) { super(message); }
}

const MAX_VISITORS = 60;
const keyOf = (r: { source: string; localId: string }) => `${r.source}/${r.localId}`;
const fullName = (r: PatientRecord) => [r.given, r.family].join(' ');

export function openDesk(db: Db, queue: Queue<JobData>, mappings: Map<string, Mapping>) {
  const clinic = (id: string) => mappings.get(id)!.source.name;

  const jobsOf = async (ws: string) =>
    (await queue.getJobs(['waiting', 'delayed', 'active', 'failed', 'prioritized'])).filter((j) => j && j.data.ws === ws);

  async function forget(ws: string) {
    for (const job of await jobsOf(ws)) await job.remove().catch(() => {});
    await db.query('delete from workspace where id=$1', [ws]);
  }

  const sending = new Set<string>();

  /** The visitor's desk, made on the first ask; later asks only report how far the filing is. */
  async function open(ws = randomBytes(16).toString('hex')) {
    const known = await db.query('update workspace set used_at=now() where id=$1 returning chart_down', [ws]);
    if (!known.rowCount && !sending.has(ws)) {
      sending.add(ws);
      try {
        await createEmpty(ws);
        await send(ws);
      } catch (error) {
        await forget(ws).catch(() => {});
        throw error;
      } finally {
        sending.delete(ws);
      }
    }
    const total = morningRun.length;
    // During an outage jobs stay queued on purpose, so the page is shown.
    if (known.rows[0]?.chart_down) return { visit: ws, working: false, done: total, total };
    const pending = (await jobsOf(ws)).filter((j) => !j.failedReason || j.finishedOn === undefined).length;
    const delivered: number = (await db.query('select count(*)::int as n from message where ws=$1', [ws])).rows[0].n;
    const working = sending.has(ws) || delivered < total || pending > 0;
    return { visit: ws, working, done: Math.max(0, Math.min(total, delivered - pending)), total };
  }

  async function createEmpty(ws = randomBytes(16).toString('hex')) {
    const old = await db.query('select id from workspace order by used_at desc offset $1', [MAX_VISITORS - 1]);
    for (const row of old.rows) await forget(row.id);
    await db.query('insert into workspace (id) values ($1)', [ws]);
    return ws;
  }

  async function deliver(ws: string, from: string, raw: unknown, turn = 1) {
    const id = String(mappings.get(from)!.source.idOf(raw));
    const { rows } = await db.query(
      'insert into message (ws, source, message_id, raw) values ($1,$2,$3,$4) on conflict (ws, source, message_id) do update set deliveries = message.deliveries + 1 returning deliveries',
      [ws, from, id, raw]);
    const n: number = rows[0].deliveries;
    await trace(db, ws, from, id, `${n > 1 ? 'arrived again' : 'arrived'} from ${clinic(from)} and put on the queue`);
    // A message that stopped before leaves a failed job behind; one message keeps one job.
    const previous = n > 1 ? await queue.getJob(`${ws}|${from}|${id}|${n - 1}`) : undefined;
    if (previous && (await previous.isFailed())) await previous.remove();
    await queue.add('file', { ws, source: from, messageId: id }, { jobId: `${ws}|${from}|${id}|${n}`, priority: turn });
  }

  /** Waits until nothing of this visitor is queued, running or waiting for a retry. */
  async function idle(ws: string, ms = 15_000) {
    const end = Date.now() + ms;
    for (;;) {
      const busy = (await jobsOf(ws)).filter((j) => !j.failedReason || j.finishedOn === undefined);
      if (busy.length === 0) break;
      if (Date.now() > end) throw new Refused('The queue is still working. Try again in a moment.');
      await new Promise((r) => setTimeout(r, 40));
    }
    // The stop reason is written just after the queue marks a job failed.
    await new Promise((r) => setTimeout(r, 60));
  }

  async function start(ws?: string) {
    const id = await createEmpty(ws);
    await send(id);
    return id;
  }

  // The visit itself stays, so a page polling during the reset is not told it has expired.
  async function reset(ws: string) {
    await touch(ws);
    for (const job of await jobsOf(ws)) await job.remove().catch(() => {});
    await transaction(db, async (tx) => {
      await tx.query('select pg_advisory_xact_lock(hashtext($1))', [ws]);
      for (const table of ['message', 'applied', 'record', 'visit', 'link', 'log']) await tx.query(`delete from ${table} where ws=$1`, [ws]);
      await tx.query('update workspace set chart_down=false, round=0, resend=null where id=$1', [ws]);
    });
    await send(ws);
  }

  async function send(ws: string) {
    // The priority is the place in the visitor's own batch, so the worker takes visitors in turns.
    for (const [i, m] of morningRun.entries()) await deliver(ws, m.from, m.raw, i + 1);
  }

  async function touch(ws: string) {
    const { rows } = await db.query('update workspace set used_at=now() where id=$1 returning chart_down, round, resend', [ws]);
    if (!rows[0]) throw new Refused('This visit has expired. Reload the page.', 404);
    return rows[0] as { chart_down: boolean; round: number; resend: { delivered: number; before: { patients: number; visits: number } } | null };
  }

  const totals = async (ws: string) => (await db.query(
    `select count(distinct r.person)::int as patients,
       (select count(*)::int from visit v join record o on o.ws=v.ws and o.source=v.source and o.local_id=v.local_id where v.ws=$1 and o.person is not null) as visits
     from record r where r.ws=$1`, [ws])).rows[0] as { patients: number; visits: number };

  async function resend(ws: string) {
    await touch(ws);
    if ((await jobsOf(ws)).some((j) => j.finishedOn === undefined)) throw new Refused('Messages are still on the queue. Wait until they are done.');
    const before = await totals(ws);
    const { rows } = await db.query('select source, raw from message where ws=$1 order by seq', [ws]);
    await db.query('update workspace set resend=$2 where id=$1', [ws, { delivered: rows.length, before }]);
    for (const [i, m] of rows.entries()) await deliver(ws, m.source, m.raw, i + 1);
  }

  async function breakChart(ws: string) {
    const state = await touch(ws);
    if (state.chart_down) throw new Refused('The chart service is already off.');
    await db.query('update workspace set chart_down=true, round=round+1, resend=null where id=$1', [ws]);
    for (const [i, m] of later.slice(state.round * 3, state.round * 3 + 3).entries()) await deliver(ws, m.from, m.raw, i + 1);
  }

  async function restoreChart(ws: string) {
    await touch(ws);
    await db.query('update workspace set chart_down=false where id=$1', [ws]);
    for (const job of await jobsOf(ws)) {
      if (!job.failedReason?.startsWith('Chart service') && !job.failedReason?.includes('fetch failed')) continue;
      const state = await job.getState();
      if (state === 'delayed') await job.promote().catch(() => {});
      if (state === 'failed') {
        await db.query('update message set stopped_reason=null where ws=$1 and source=$2 and message_id=$3', [ws, job.data.source, job.data.messageId]);
        await job.retry('failed', { resetAttemptsMade: true, resetAttemptsStarted: true }).catch(() => {});
      }
    }
  }

  /** Lines for the visits that move when their patient's record does. */
  async function traceRecord(tx: Tx, ws: string, source: string, localId: string, line: string) {
    const { rows } = await tx.query(
      'select message_id from record where ws=$1 and source=$2 and local_id=$3 union all select message_id from visit where ws=$1 and source=$2 and local_id=$3', [ws, source, localId]);
    for (const r of rows) await trace(tx, ws, source, r.message_id, line);
  }

  async function join(tx: Tx, ws: string, record: { source: string; localId: string }, person: number | null, by: 'person' | 'loosened rule', rule: string) {
    const { rows } = await tx.query('select person, held_against, held_rule from record where ws=$1 and source=$2 and local_id=$3', [ws, record.source, record.localId]);
    const to = person ?? Number((await tx.query("select nextval('person_id') as id")).rows[0].id);
    await tx.query('insert into link (ws, source, local_id, prev_person, prev_held, prev_rule, by_whom, rule) values ($1,$2,$3,$4,$5,$6,$7,$8)',
      [ws, record.source, record.localId, rows[0].person, rows[0].held_against, rows[0].held_rule, by, rule]);
    await tx.query('update record set person=$4, held_against=null, held_rule=null where ws=$1 and source=$2 and local_id=$3', [ws, record.source, record.localId, to]);
  }

  const parseRef = (ref: string) => {
    const [source, localId] = String(ref).split('/');
    return { source, localId };
  };

  async function answer(ws: string, ref: string, verdict: string) {
    await touch(ws);
    if (verdict !== 'same' && verdict !== 'not_same') throw new Refused('Answer "same" or "not_same".', 422);
    const record = parseRef(ref);
    await transaction(db, async (tx) => {
      await tx.query('select pg_advisory_xact_lock(hashtext($1))', [ws]);
      const held = (await tx.query('select held_against from record where ws=$1 and source=$2 and local_id=$3 and person is null', [ws, record.source, record.localId])).rows[0];
      if (!held) throw new Refused('This case is already answered.');
      const other = held.held_against
        ? (await tx.query('select person from record where ws=$1 and source=$2 and local_id=$3', [ws, held.held_against.source, held.held_against.localId])).rows[0]
        : undefined;
      if (verdict === 'same' && !other?.person) throw new Refused('The other record is no longer filed.');
      await join(tx, ws, record, verdict === 'same' ? Number(other.person) : null, 'person',
        verdict === 'same' ? 'A person said these are the same patient.' : 'A person said these are two patients.');
      await traceRecord(tx, ws, record.source, record.localId,
        verdict === 'same' ? 'a person answered "Same person", filed in that chart' : 'a person answered "Not the same", filed in its own chart');
    });
  }

  function loosening(id: unknown): LoosenId {
    const known = LOOSENINGS.find((l) => l.id === id);
    if (!known) throw new Refused('Choose a rule from the list.', 422);
    return known.id;
  }

  async function applyLoosened(ws: string, id: string) {
    await touch(ws);
    const loosen = loosening(id);
    await transaction(db, async (tx) => {
      await tx.query('select pg_advisory_xact_lock(hashtext($1))', [ws]);
      const pairs = wouldMerge(await candidates(tx, ws), loosen);
      if (!pairs.length) throw new Refused('This rule has nothing left to merge.');
      for (const [x, y] of pairs) {
        const [keep, move] = x.person !== null ? [x, y] : [y, x];
        if (keep.person === null) continue;
        await join(tx, ws, move.record, keep.person, 'loosened rule', compare(x.record, y.record, loosen).rule.text);
        await traceRecord(tx, ws, move.record.source, move.record.localId, 'merged by a loosened rule');
      }
    });
  }

  async function undo(ws: string, linkId: number) {
    await touch(ws);
    if (!Number.isSafeInteger(linkId)) throw new Refused('Unknown merge.', 422);
    await transaction(db, async (tx) => {
      await tx.query('select pg_advisory_xact_lock(hashtext($1))', [ws]);
      const l = (await tx.query('update link l set undone=true where id=$1 and ws=$2 and not undone and not exists (select 1 from link n where n.ws=l.ws and n.source=l.source and n.local_id=l.local_id and n.id>l.id and not n.undone) returning *', [linkId, ws])).rows[0];
      if (!l) throw new Refused('This merge is already taken apart.');
      // A merge made on arrival had no earlier chart, so it gets a new one; a held record goes back to waiting.
      let person: number | null = l.prev_person === null ? null : Number(l.prev_person);
      if (person === null && !l.prev_held) person = Number((await tx.query("select nextval('person_id') as id")).rows[0].id);
      await tx.query('update record set person=$4, held_against=$5, held_rule=$6 where ws=$1 and source=$2 and local_id=$3',
        [ws, l.source, l.local_id, person, l.prev_held, l.prev_rule]);
      await traceRecord(tx, ws, l.source, l.local_id, 'the merge was taken apart');
    });
  }

  async function traceLines(ws: string, source: string, messageId: string) {
    await touch(ws);
    const { rows } = await db.query("select to_char(at at time zone 'utc', 'HH24:MI:SS.MS') as at, line from log where ws=$1 and source=$2 and message_id=$3 order by id", [ws, source, messageId]);
    return rows.map((r) => `${r.at}  ${r.line}`);
  }

  const visitRows = async (ws: string) => (await db.query('select count(*)::int as n from visit where ws=$1', [ws])).rows[0].n as number;

  async function state(ws: string, loosen?: string) {
    const w = await touch(ws);
    const records = (await db.query('select source, local_id, data, person, held_against, held_rule from record where ws=$1 order by seq', [ws])).rows;
    const visits = (await db.query('select source, visit_id, local_id, day, reason, message_id, waited from visit where ws=$1 order by day', [ws])).rows;
    const messages = (await db.query('select source, message_id, kind, subject, stopped_reason, deliveries from message where ws=$1 order by seq', [ws])).rows;
    // Only the latest merge of a record can be taken apart, so only that one is listed.
    const links = (await db.query('select * from (select distinct on (source, local_id) id, source, local_id, by_whom, rule from link where ws=$1 and not undone order by source, local_id, id desc) l order by id', [ws])).rows;
    const jobs = await jobsOf(ws);

    const recordOf = new Map(records.map((r) => [`${r.source}/${r.local_id}`, r]));
    const list = messages.map((m) => {
      const visit = m.kind === 'visit' ? visits.find((v) => v.source === m.source && v.visit_id === m.subject) : undefined;
      const record = recordOf.get(`${m.source}/${visit ? visit.local_id : m.subject}`);
      let status: 'filed' | 'held' | 'stopped' | 'waiting' | 'queued' = 'queued';
      let note = '';
      if (m.stopped_reason) { status = 'stopped'; note = m.stopped_reason; }
      else if (visit && !record) { status = 'waiting'; note = 'Waiting for its patient to arrive'; }
      else if (record) {
        status = record.person === null ? 'held' : 'filed';
        if (status === 'held') note = 'Waiting for your answer';
        if (visit?.waited) note = `${note ? `${note}. ` : ''}Arrived early and waited for its patient`;
      }
      const who = record ? fullName(record.data) : '';
      const what = visit ? `Visit: ${visit.reason}${who ? `, ${who}` : ''}` : m.kind === 'patient' && who ? `Patient: ${who}` : 'Message';
      return { source: m.source as string, id: m.message_id as string, clinic: clinic(m.source), what, status, note, deliveries: m.deliveries as number };
    });

    const heldRecords = records.filter((r) => r.person === null && r.held_against);
    const first = heldRecords[0];
    const against = first && recordOf.get(`${first.held_against.source}/${first.held_against.localId}`);
    const visitsOf = (r: any) => visits.filter((v) => v.source === r.source && v.local_id === r.local_id);
    const theCase = first && against ? {
      ref: keyOf({ source: first.source, localId: first.local_id }),
      records: [against, first].map((r) => ({ clinic: clinic(r.source), name: fullName(r.data), visits: visitsOf(r).length })),
      rule: first.held_rule.text as string,
      fields: compare(against.data, first.data).fields.filter((f) => f.a || f.b),
    } : null;

    const merges = links.map((l) => {
      const r = recordOf.get(`${l.source}/${l.local_id}`)!;
      const chart = records.filter((x) => r.person !== null && x.person === r.person);
      return {
        link: Number(l.id), by: l.by_whom as string, rule: l.rule as string,
        name: chart[0] ? fullName(chart[0].data) : fullName(r.data),
        records: chart.map((x) => ({ clinic: clinic(x.source), name: fullName(x.data) })),
        visits: chart.flatMap((x) => visitsOf(x).map((v) => ({ clinic: clinic(x.source), day: v.day as string, reason: v.reason as string })))
          .sort((a, b) => a.day.localeCompare(b.day)),
      };
    }).filter((m) => m.records.length > 1 || m.by === 'person');

    const chosen = loosen ? loosening(loosen) : undefined;
    const proposals = chosen
      ? wouldMerge(await candidates(db, ws), chosen).map(([x, y]) => ({
          wrong: !samePerson.has(`${keyOf(x.record)}+${keyOf(y.record)}`),
          records: [x, y].map((c) => ({ clinic: clinic(c.record.source), name: fullName(c.record), visits: visits.filter((v) => v.source === c.record.source && v.local_id === c.record.localId).length })),
          fields: compare(x.record, y.record).fields.filter((f) => f.a || f.b),
        }))
      : [];

    const now = Date.now();
    const queued = await Promise.all(jobs.map(async (j) => ({ job: j, state: await j.getState() })));
    const pending = queued.filter((q) => q.state !== 'failed');
    const held = list.filter((m) => m.status === 'held').length;

    return {
      counts: {
        received: list.length, filed: list.filter((m) => m.status === 'filed').length, held,
        stopped: list.filter((m) => m.status === 'stopped').length, queued: list.filter((m) => m.status === 'queued' || m.status === 'waiting').length,
        ...(await totals(ws)),
      },
      chartDown: w.chart_down,
      canBreak: w.round * 3 < later.length,
      resend: w.resend,
      case: theCase,
      cases: heldRecords.length,
      messages: list,
      merges,
      loosenings: LOOSENINGS,
      proposals,
      queue: {
        waiting: queued.filter((q) => q.state === 'waiting' || q.state === 'prioritized').length,
        delayed: queued.filter((q) => q.state === 'delayed').length,
        active: queued.filter((q) => q.state === 'active').length,
        failed: queued.filter((q) => q.state === 'failed').length,
        oldestSeconds: pending.length ? Math.max(0, Math.round((now - Math.min(...pending.map((q) => q.job.timestamp))) / 1000)) : 0,
        jobs: queued.filter((q) => q.job.failedReason).map((q) => ({
          source: q.job.data.source, id: q.job.data.messageId, clinic: clinic(q.job.data.source), state: q.state,
          tries: q.job.attemptsMade, maxTries: TRIES, error: q.job.failedReason,
          waitSeconds: q.state === 'failed' ? null : delayAfter(q.job.attemptsMade) / 1000,
        })),
      },
    };
  }

  return { createEmpty, open, start, reset, deliver, idle, resend, breakChart, restoreChart, answer, applyLoosened, undo, state, trace: traceLines, visitRows };
}

export type Desk = ReturnType<typeof openDesk>;

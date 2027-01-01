import express from 'express';
import { decide, type Candidate } from '../match/rules.js';
import type { Canonical, PatientRecord, VisitRecord } from '../match/types.js';
import { trace, transaction, type Db, type Tx } from './db.js';

export type Outcome = 'written' | 'duplicate';

export async function candidates(tx: Db | Tx, ws: string): Promise<Candidate[]> {
  const { rows } = await tx.query('select data, person from record where ws=$1 order by seq', [ws]);
  return rows.map((r) => ({ record: r.data as PatientRecord, person: r.person === null ? null : Number(r.person) }));
}

const newPerson = async (tx: Tx) => Number((await tx.query("select nextval('person_id') as id")).rows[0].id);

async function writePatient(tx: Tx, ws: string, messageId: string, p: PatientRecord) {
  const known = await tx.query('update record set data=$4 where ws=$1 and source=$2 and local_id=$3 returning local_id', [ws, p.source, p.localId, p]);
  if (known.rowCount) return trace(tx, ws, p.source, messageId, 'updated the details of a record already filed');

  const decision = decide(p, await candidates(tx, ws));
  const person = decision.action === 'ask' ? null : decision.action === 'link' ? decision.person : await newPerson(tx);
  await tx.query('insert into record (ws, source, local_id, data, person, held_against, held_rule, message_id) values ($1,$2,$3,$4,$5,$6,$7,$8)',
    [ws, p.source, p.localId, p, person,
      decision.action === 'ask' ? { source: decision.against.source, localId: decision.against.localId } : null,
      decision.action === 'ask' ? decision.rule : null, messageId]);
  if (decision.action === 'link') {
    await tx.query("insert into link (ws, source, local_id, by_whom, rule) values ($1,$2,$3,'rule',$4)", [ws, p.source, p.localId, decision.rule.text]);
  }
  await trace(tx, ws, p.source, messageId,
    decision.action === 'ask' ? `held for a person. Rule: ${decision.rule.text}`
      : decision.action === 'link' ? `filed in an existing chart. Rule: ${decision.rule.text}` : 'filed in a new chart');

  const early = await tx.query('select message_id from visit where ws=$1 and source=$2 and local_id=$3', [ws, p.source, p.localId]);
  for (const v of early.rows) {
    await trace(tx, ws, p.source, v.message_id, person === null ? 'patient arrived, now waiting for a person' : 'patient arrived, visit filed in the chart');
  }
}

async function writeVisit(tx: Tx, ws: string, messageId: string, v: VisitRecord) {
  const owner = (await tx.query('select person from record where ws=$1 and source=$2 and local_id=$3', [ws, v.source, v.patientLocalId])).rows[0];
  await tx.query(
    'insert into visit (ws, source, visit_id, local_id, day, reason, message_id, waited) values ($1,$2,$3,$4,$5,$6,$7,$8) on conflict (ws, source, visit_id) do update set day=excluded.day, reason=excluded.reason',
    [ws, v.source, v.visitId, v.patientLocalId, v.day, v.reason, messageId, !owner]);
  await trace(tx, ws, v.source, messageId,
    !owner ? 'visit kept, waiting for the patient to arrive' : owner.person === null ? 'visit kept, its patient is waiting for a person' : 'visit filed in the chart');
}

/** The key and the write share one transaction, so a second delivery finds the key and writes nothing. */
export async function file(db: Db, ws: string, message: Canonical): Promise<Outcome> {
  const source = message.kind === 'patient' ? message.patient.source : message.visit.source;
  return transaction(db, async (tx) => {
    // One visitor's messages are matched one at a time, also when several workers run.
    await tx.query('select pg_advisory_xact_lock(hashtext($1))', [ws]);
    const key = await tx.query('insert into applied (ws, source, message_id) values ($1,$2,$3) on conflict do nothing', [ws, source, message.messageId]);
    if (!key.rowCount) {
      await trace(tx, ws, source, message.messageId, 'already in the chart, nothing written');
      return 'duplicate';
    }
    if (message.kind === 'patient') await writePatient(tx, ws, message.messageId, message.patient);
    else await writeVisit(tx, ws, message.messageId, message.visit);
    return 'written';
  });
}

/** Our own stand-in for the chart system. It answers 503 for a visitor who switched it off. */
export function chartService(db: Db) {
  const app = express();
  app.use(express.json({ limit: '32kb' }));
  app.post('/file', async (req, res) => {
    const { ws, message } = req.body as { ws: string; message: Canonical };
    const state = (await db.query('select chart_down from workspace where id=$1', [ws])).rows[0];
    if (!state) return void res.status(404).json({ error: 'unknown visitor' });
    if (state.chart_down) return void res.status(503).json({ error: 'service unavailable' });
    res.json({ outcome: await file(db, ws, message) });
  });
  return app;
}

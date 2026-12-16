import { Injectable } from '@nestjs/common';
import { PoolClient } from 'pg';
import { DbService, SESSION_TABLES } from './db';
import { LABS, resultPayload } from './labs';
import { buildDiagnosticReport } from './fhir';
import { orderId, resultId } from './ids';

export const CRITERIA = [
  { code: 'F1', text: 'Parent or sibling with cancer diagnosed before age 50 (invented criterion)' },
  { code: 'F2', text: 'Two or more relatives with the same cancer type (invented criterion)' },
  { code: 'D1', text: 'Own diagnosis before age 45 (invented criterion)' },
  { code: 'V1', text: 'Relative with a known family variant on file (invented criterion)' },
  { code: 'C1', text: 'Family history of sudden cardiac event under age 40 (invented criterion)' },
  { code: 'P1', text: 'Medication list includes a drug with an illustrative gene interaction (invented criterion)' },
];

const FIRST = ['Maren', 'Teo', 'Ilsa', 'Corin', 'Basil', 'Nadia', 'Orrin', 'Pia', 'Soren', 'Wren', 'Lior', 'Hana', 'Dov', 'Esme', 'Rafe', 'Tamsin', 'Ugo', 'Vera', 'Yan', 'Zuri'];
const LAST = ['Aldous', 'Brightwell', 'Calloway', 'Dunmore', 'Everhart', 'Fenwick', 'Galloway', 'Harcourt', 'Ismay', 'Jessop'];

export const PATIENT_COUNT = 40;
export const ORDER_COUNT = 25;
const ORDER_RESULTS = 12;
const DAY = 86400000;

export const patientId = (i: number) => `P-${String(i + 1).padStart(3, '0')}`;

export function seedPatients() {
  return Array.from({ length: PATIENT_COUNT }, (_, i) => {
    const reasons = [CRITERIA[i % 6]];
    if (i % 3 === 0) reasons.push(CRITERIA[(i + 2) % 6]);
    return {
      id: patientId(i),
      name: `${FIRST[i % 20]} ${LAST[(i * 7 + 3) % 10]}`,
      age: 28 + ((i * 11) % 40),
      sex: i % 2 === 0 ? 'F' : 'M',
      reasons,
    };
  });
}

export const reportId = (resultId: string) => `dr-${resultId.toLowerCase()}`;

@Injectable()
export class SeedService {
  private ready = new Set<string>();
  constructor(private readonly db: DbService) {}

  async ensure(sid: string): Promise<void> {
    if (this.ready.has(sid)) return;
    await this.db.tx(async (c) => {
      await c.query('SELECT pg_advisory_xact_lock(hashtext($1))', [sid]);
      const have = await c.query('SELECT 1 FROM sessions WHERE sid=$1', [sid]);
      if (have.rowCount) return;
      await this.purgeOld(c);
      await c.query('INSERT INTO sessions(sid) VALUES ($1)', [sid]);
      await this.seed(c, sid);
    });
    this.ready.add(sid);
  }

  async reset(sid: string): Promise<void> {
    await this.db.tx(async (c) => {
      await c.query('SELECT pg_advisory_xact_lock(hashtext($1))', [sid]);
      await this.wipe(c, sid);
      await c.query('INSERT INTO sessions(sid) VALUES ($1)', [sid]);
      await this.seed(c, sid);
    });
    this.ready.add(sid);
  }

  private async wipe(c: PoolClient, sid: string): Promise<void> {
    for (const t of SESSION_TABLES) await c.query(`DELETE FROM ${t} WHERE sid=$1`, [sid]);
    await c.query('DELETE FROM sessions WHERE sid=$1', [sid]);
  }

  private async purgeOld(c: PoolClient): Promise<void> {
    const old = await c.query("SELECT sid FROM sessions WHERE created_at < now() - interval '2 hours' LIMIT 200");
    for (const r of old.rows) {
      await this.wipe(c, r.sid);
      this.ready.delete(r.sid);
    }
  }

  private async seed(c: PoolClient, sid: string): Promise<void> {
    const now = Date.now();
    const patients = seedPatients();
    for (let i = 0; i < patients.length; i++) {
      const p = patients[i];
      const consented = i < ORDER_COUNT;
      await c.query(
        'INSERT INTO patients(sid,id,name,age,sex,reasons,consented_at,consented_by) VALUES ($1,$2,$3,$4,$5,$6,$7,$8)',
        [sid, p.id, p.name, p.age, p.sex, JSON.stringify(p.reasons), consented ? new Date(now - (20 + i) * DAY) : null, consented ? p.name : null],
      );
    }
    for (let i = 0; i < ORDER_COUNT; i++) await this.seedOrder(c, sid, i, now, patients[i]);
    await this.seedOrphan(c, sid, now);
    await c.query(
      "INSERT INTO webhook_log(sid,at,lab_code,external_id,http_status,outcome) VALUES ($1,$2,'QF','RES-QF-100200',200,'duplicate ignored: result already stored (scripted fault)')",
      [sid, new Date(now - 2 * DAY)],
    );
  }

  private async seedOrder(c: PoolClient, sid: string, i: number, now: number, p: { id: string; name: string }) {
    const lab = LABS[i % 3];
    const labRef = `${lab.code}-${100200 + i}`;
    const dead = i === 22;
    const stale = i >= 19 && i <= 21;
    const resulted = i < ORDER_RESULTS;
    const ageDays = resulted ? 15 + i : stale ? 8 + (i - 19) * 2 : dead ? 1 : 1 + (i % 4);
    const created = now - ageDays * DAY;
    const status = resulted ? 'resulted' : dead ? 'consented' : 'accepted';
    const id = orderId(1000 + i);
    await c.query(
      `INSERT INTO orders(sid,id,patient_id,lab_code,status,idempotency_key,lab_ref,attempts,last_error,outbox_status,created_at)
       VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)`,
      [sid, id, p.id, lab.code, status, `seed-key-${i}`, dead ? null : labRef, dead ? 3 : 1,
        dead ? 'lab API timed out after 3 attempts (scripted fault)' : null, dead ? 'dead' : 'sent', new Date(created)],
    );
    const ev = async (n: number, from: string | null, to: string, note: string) =>
      c.query('INSERT INTO order_events(sid,order_id,at,from_status,to_status,note) VALUES ($1,$2,$3,$4,$5,$6)',
        [sid, id, new Date(created + n * 60000), from, to, note]);
    await ev(0, null, 'draft', 'order drafted');
    await ev(1, 'draft', 'consented', 'consent on file');
    if (dead) {
      await ev(2, null, 'consented', 'attempt 1: lab API timed out; backoff 200 ms');
      await ev(3, null, 'consented', 'attempt 2: lab API timed out; backoff 400 ms');
      await ev(4, null, 'consented', 'attempt 3: lab API timed out; dead-lettered, waiting for Retry');
      return;
    }
    await ev(2, 'consented', 'submitted', `sent to ${lab.name}`);
    await ev(3, 'submitted', 'accepted', `lab accepted as ${labRef}`);
    if (!resulted) return;
    const rsId = resultId(i + 1);
    const issued = new Date(created + lab.turnaroundDays * DAY);
    const payload = resultPayload(lab, labRef, p.id, i, issued);
    await c.query(
      `INSERT INTO results(sid,id,lab_code,external_id,lab_ref,order_id,patient_hint,summary,payload,received_at)
       VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)`,
      [sid, rsId, lab.code, payload.externalId, labRef, id, p.id, payload.interpretation, JSON.stringify(payload), issued],
    );
    const report = buildDiagnosticReport({
      reportId: reportId(rsId), patientId: p.id, patientName: p.name, orderId: id, labName: lab.name,
      panel: lab.panel, externalId: payload.externalId, interpretation: payload.interpretation, issued: payload.issued,
    });
    await c.query(
      'INSERT INTO ehr_reports(sid,id,patient_id,order_id,result_id,report,delivered_at) VALUES ($1,$2,$3,$4,$5,$6,$7)',
      [sid, reportId(rsId), p.id, id, rsId, JSON.stringify(report), issued],
    );
    await ev(lab.turnaroundDays * 1440, 'accepted', 'resulted', `result ${payload.externalId} delivered to the EHR as ${reportId(rsId)}`);
  }

  private async seedOrphan(c: PoolClient, sid: string, now: number): Promise<void> {
    const lab = LABS[1];
    const payload = resultPayload(lab, 'BM-900001', patientId(13), 2, new Date(now - DAY));
    await c.query(
      `INSERT INTO results(sid,id,lab_code,external_id,lab_ref,order_id,patient_hint,summary,payload,received_at)
       VALUES ($1,$9,$2,$3,$4,NULL,$5,$6,$7,$8)`,
      [sid, lab.code, payload.externalId, payload.labRef, payload.patientHint, payload.interpretation, JSON.stringify(payload), new Date(now - DAY), resultId(ORDER_RESULTS + 1)],
    );
    await c.query(
      "INSERT INTO webhook_log(sid,at,lab_code,external_id,http_status,outcome) VALUES ($1,$2,$3,$4,200,'stored, no matching order (scripted fault)')",
      [sid, new Date(now - DAY), lab.code, payload.externalId],
    );
  }
}

import { Injectable } from '@nestjs/common';
import { DbService } from './db';
import { DomainError } from './errors';
import { orderId } from './ids';
import { labByCode, LABS } from './labs';

export const MAX_ATTEMPTS = 3;
export const STATES = ['draft', 'consented', 'submitted', 'accepted', 'resulted'];

const mapEvent = (e: any) => ({ at: e.at.toISOString(), from: e.from_status, to: e.to_status, note: e.note });

export const mapOrder = (o: any, events: any[], patientName?: string) => ({
  id: o.id,
  patientId: o.patient_id,
  patientName: patientName ?? o.patient_name ?? o.patient_id,
  labCode: o.lab_code,
  status: o.status,
  idempotencyKey: o.idempotency_key,
  labRef: o.lab_ref,
  attempts: o.attempts,
  lastError: o.last_error,
  outboxStatus: o.outbox_status,
  createdAt: o.created_at.toISOString(),
  ageDays: Math.floor((Date.now() - o.created_at.getTime()) / 86400000),
  events: events.filter((e) => e.order_id === o.id).map(mapEvent),
});

@Injectable()
export class OrdersService {
  constructor(private readonly db: DbService) {}

  async list(sid: string, status?: string) {
    const rows = await this.db.q(
      `SELECT o.*, p.name AS patient_name FROM orders o JOIN patients p ON p.sid=o.sid AND p.id=o.patient_id
       WHERE o.sid=$1 AND ($2::text IS NULL OR o.status=$2) ORDER BY o.id DESC`,
      [sid, status ?? null],
    );
    return this.withEvents(sid, rows);
  }

  async get(sid: string, id: string) {
    const rows = await this.db.q(
      `SELECT o.*, p.name AS patient_name FROM orders o JOIN patients p ON p.sid=o.sid AND p.id=o.patient_id
       WHERE o.sid=$1 AND o.id=$2`,
      [sid, id],
    );
    if (!rows.length) throw new DomainError('NOT_FOUND', `order ${id} not found`);
    return (await this.withEvents(sid, rows))[0];
  }

  private async withEvents(sid: string, rows: any[]) {
    if (!rows.length) return [];
    const ids = rows.map((r) => r.id);
    const ev = await this.db.q('SELECT * FROM order_events WHERE sid=$1 AND order_id = ANY($2) ORDER BY seq', [sid, ids]);
    return rows.map((r) => mapOrder(r, ev));
  }

  async recordConsent(sid: string, patientId: string, educationViewed: boolean, signedBy: string) {
    if (!educationViewed) throw new DomainError('EDUCATION_REQUIRED', 'the patient education page must be reviewed before consent is recorded');
    if (!signedBy.trim()) throw new DomainError('SIGNATURE_REQUIRED', 'a signer name is required');
    const rows = await this.db.q(
      `UPDATE patients SET consented_at=COALESCE(consented_at, now()), consented_by=COALESCE(consented_by,$3)
       WHERE sid=$1 AND id=$2 RETURNING id`,
      [sid, patientId, signedBy.trim()],
    );
    if (!rows.length) throw new DomainError('NOT_FOUND', `patient ${patientId} not found`);
  }

  async place(sid: string, patientId: string, labCode: string, key: string) {
    if (!key.trim()) throw new DomainError('KEY_REQUIRED', 'an idempotency key is required');
    const lab = labByCode(labCode);
    if (!lab) throw new DomainError('UNKNOWN_LAB', `unknown lab ${labCode}`);
    const existing = await this.byKey(sid, key);
    if (existing) return { order: await this.get(sid, existing), replayed: true };
    const pat = await this.db.q('SELECT consented_at FROM patients WHERE sid=$1 AND id=$2', [sid, patientId]);
    if (!pat.length) throw new DomainError('NOT_FOUND', `patient ${patientId} not found`);
    if (!pat[0].consented_at) throw new DomainError('CONSENT_REQUIRED', 'consent must be recorded before an order can be placed');
    let id = '';
    const created = await this.db.tx(async (c) => {
      await c.query('SELECT pg_advisory_xact_lock(hashtext($1))', [sid]);
      const top = await c.query("SELECT COALESCE(MAX(substring(id from '^ORD-(\\d+)$')::int), 999) AS n FROM orders WHERE sid=$1", [sid]);
      id = orderId(Number(top.rows[0].n) + 1);
      const ins = await c.query(
        `INSERT INTO orders(sid,id,patient_id,lab_code,status,idempotency_key,created_at)
         VALUES ($1,$2,$3,$4,'consented',$5,now()) ON CONFLICT (sid, idempotency_key) DO NOTHING RETURNING id`,
        [sid, id, patientId, labCode, key],
      );
      if (!ins.rowCount) return false;
      await c.query(
        `INSERT INTO order_events(sid,order_id,at,from_status,to_status,note) VALUES
         ($1,$2,now(),NULL,'draft','order drafted'),
         ($1,$2,now(),'draft','consented','consent on file; idempotency key ' || $3)`,
        [sid, id, key],
      );
      return true;
    });
    if (!created) return { order: await this.get(sid, (await this.byKey(sid, key))!), replayed: true };
    await this.dispatch(sid, id);
    return { order: await this.get(sid, id), replayed: false };
  }

  private async byKey(sid: string, key: string): Promise<string | undefined> {
    const r = await this.db.q('SELECT id FROM orders WHERE sid=$1 AND idempotency_key=$2', [sid, key]);
    return r[0]?.id;
  }

  async retry(sid: string, orderId: string) {
    const o = await this.get(sid, orderId);
    if (o.status !== 'consented') return o;
    await this.dispatch(sid, orderId);
    return this.get(sid, orderId);
  }

  async armFault(sid: string, count: number): Promise<number> {
    const n = Math.max(0, Math.min(10, Math.floor(count)));
    await this.db.q('UPDATE sessions SET lab_fail_next=$2 WHERE sid=$1', [sid, n]);
    return n;
  }

  async labFailNext(sid: string): Promise<number> {
    const r = await this.db.q('SELECT lab_fail_next FROM sessions WHERE sid=$1', [sid]);
    return r[0]?.lab_fail_next ?? 0;
  }

  private async dispatch(sid: string, orderId: string): Promise<void> {
    const claimed = await this.db.q(
      "UPDATE orders SET outbox_status='sending' WHERE sid=$1 AND id=$2 AND status='consented' AND outbox_status<>'sending' RETURNING *",
      [sid, orderId],
    );
    if (!claimed.length) return;
    const o = claimed[0];
    const lab = LABS.find((l) => l.code === o.lab_code)!;
    const event = (from: string | null, to: string, note: string) =>
      this.db.q('INSERT INTO order_events(sid,order_id,at,from_status,to_status,note) VALUES ($1,$2,now(),$3,$4,$5)', [sid, orderId, from, to, note]);
    for (let n = 1; n <= MAX_ATTEMPTS; n++) {
      const failed = await this.db.q(
        'UPDATE sessions SET lab_fail_next=lab_fail_next-1 WHERE sid=$1 AND lab_fail_next>0 RETURNING lab_fail_next', [sid]);
      await this.db.q('UPDATE orders SET attempts=attempts+1 WHERE sid=$1 AND id=$2', [sid, orderId]);
      if (failed.length) {
        const back = 200 * 2 ** (n - 1);
        await event('consented', 'consented', `attempt ${n}: lab API timed out; ${n < MAX_ATTEMPTS ? `retry after ${back} ms backoff` : 'giving up'}`);
        continue;
      }
      const labRef = `${lab.code}-${300000 + Math.floor(Math.random() * 600000)}`;
      await this.db.q("UPDATE orders SET status='accepted', lab_ref=$3, outbox_status='sent', last_error=NULL WHERE sid=$1 AND id=$2", [sid, orderId, labRef]);
      await event('consented', 'submitted', `sent to ${lab.name} (attempt ${n})`);
      await event('submitted', 'accepted', `lab accepted as ${labRef}`);
      return;
    }
    const msg = `lab API timed out after ${MAX_ATTEMPTS} attempts`;
    await this.db.q("UPDATE orders SET outbox_status='dead', last_error=$3 WHERE sid=$1 AND id=$2", [sid, orderId, msg]);
    await event('consented', 'consented', `dead-lettered: ${msg}; use Retry`);
  }
}

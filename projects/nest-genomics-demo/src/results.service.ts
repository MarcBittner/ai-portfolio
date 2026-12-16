import { Injectable, OnModuleInit } from '@nestjs/common';
import { PoolClient } from 'pg';
import { DbService } from './db';
import { DomainError } from './errors';
import { buildDiagnosticReport, fhirValidator } from './fhir';
import { labByCode, LABS, resultPayload, signBody, verifySignature } from './labs';
import { resultId } from './ids';
import { reportId } from './seed';
import { OrdersService } from './orders.service';

export interface IngestOutcome {
  httpStatus: number;
  outcome: string;
  resultId: string | null;
  duplicate: boolean;
  matched: boolean;
}

const inReportOrder = (doc: Record<string, unknown>): Record<string, unknown> => {
  const keys = Object.keys(buildDiagnosticReport({
    reportId: '', patientId: '', patientName: '', orderId: '', labName: '', panel: '', externalId: '', interpretation: '', issued: '',
  }));
  const rank = (k: string) => (keys.includes(k) ? keys.indexOf(k) : keys.length);
  return Object.fromEntries(Object.entries(doc).sort(([a], [b]) => rank(a) - rank(b)));
};

const mapResult = (r: any, suggested?: string | null) => ({
  id: r.id,
  externalId: r.external_id,
  labCode: r.lab_code,
  labRef: r.lab_ref,
  orderId: r.order_id,
  matched: !!r.order_id,
  receivedAt: r.received_at.toISOString(),
  summary: r.summary,
  patientHint: r.patient_hint,
  suggestedOrderId: suggested ?? null,
});

@Injectable()
export class ResultsService implements OnModuleInit {
  constructor(private readonly db: DbService, private readonly orders: OrdersService) {}

  onModuleInit(): void {
    fhirValidator();
  }

  private async log(sid: string, labCode: string, externalId: string | null, httpStatus: number, outcome: string) {
    await this.db.q(
      'INSERT INTO webhook_log(sid,at,lab_code,external_id,http_status,outcome) VALUES ($1,now(),$2,$3,$4,$5)',
      [sid, labCode, externalId, httpStatus, outcome],
    );
  }

  async ingest(sid: string, labCode: string, rawBody: string | Buffer, signature: string | undefined): Promise<IngestOutcome> {
    const res = (httpStatus: number, outcome: string, extra: Partial<IngestOutcome> = {}): IngestOutcome =>
      ({ httpStatus, outcome, resultId: null, duplicate: false, matched: false, ...extra });
    if (!labByCode(labCode)) return res(400, `unknown lab ${labCode}`);
    if (!verifySignature(labCode, rawBody, signature)) {
      await this.log(sid, labCode, null, 401, 'rejected: signature does not match');
      return res(401, 'rejected: signature does not match');
    }
    let body: any;
    try {
      body = JSON.parse(rawBody.toString());
    } catch {
      await this.log(sid, labCode, null, 400, 'rejected: body is not JSON');
      return res(400, 'rejected: body is not JSON');
    }
    if (typeof body?.externalId !== 'string' || typeof body?.labRef !== 'string') {
      await this.log(sid, labCode, null, 400, 'rejected: externalId and labRef are required');
      return res(400, 'rejected: externalId and labRef are required');
    }
    const out = await this.db.tx(async (c) => {
      const order = (await c.query('SELECT * FROM orders WHERE sid=$1 AND lab_code=$2 AND lab_ref=$3 FOR UPDATE', [sid, labCode, body.labRef])).rows[0];
      await c.query('SELECT pg_advisory_xact_lock(hashtext($1))', [sid]);
      const top = await c.query("SELECT COALESCE(MAX(substring(id from '^RS-(\\d+)$')::int), 0) AS n FROM results WHERE sid=$1", [sid]);
      const rid = resultId(Number(top.rows[0].n) + 1);
      const ins = await c.query(
        `INSERT INTO results(sid,id,lab_code,external_id,lab_ref,order_id,patient_hint,summary,payload,received_at)
         VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,now()) ON CONFLICT (sid, lab_code, external_id) DO NOTHING RETURNING id`,
        [sid, rid, labCode, body.externalId, body.labRef, order?.id ?? null, body.patientHint ?? null,
          String(body.interpretation ?? ''), JSON.stringify(body)],
      );
      if (!ins.rowCount) return res(200, 'duplicate ignored: result already stored', { duplicate: true });
      if (!order) return res(200, 'stored, no matching order: see reconciliation', { resultId: rid });
      await this.deliver(c, sid, order, rid, body);
      return res(200, `matched to ${order.id}, delivered to the EHR as ${reportId(rid)}`, { resultId: rid, matched: true });
    });
    await this.log(sid, labCode, body.externalId, out.httpStatus, out.outcome);
    return out;
  }

  private async deliver(c: PoolClient, sid: string, order: any, rid: string, body: any): Promise<void> {
    const lab = LABS.find((l) => l.code === order.lab_code)!;
    const pat = (await c.query('SELECT name FROM patients WHERE sid=$1 AND id=$2', [sid, order.patient_id])).rows[0];
    const report = buildDiagnosticReport({
      reportId: reportId(rid),
      patientId: order.patient_id,
      patientName: pat.name,
      orderId: order.id,
      labName: lab.name,
      panel: lab.panel,
      externalId: body.externalId,
      interpretation: String(body.interpretation ?? 'no interpretation supplied'),
      issued: new Date(body.issued ?? Date.now()).toISOString(),
    });
    const check = fhirValidator();
    if (!check(report)) throw new Error('DiagnosticReport failed FHIR R4 validation: ' + JSON.stringify(check.errors));
    await c.query(
      'INSERT INTO ehr_reports(sid,id,patient_id,order_id,result_id,report,delivered_at) VALUES ($1,$2,$3,$4,$5,$6,now())',
      [sid, reportId(rid), order.patient_id, order.id, rid, JSON.stringify(report)],
    );
    if (order.status !== 'resulted') {
      await c.query("UPDATE orders SET status='resulted' WHERE sid=$1 AND id=$2", [sid, order.id]);
      await c.query(
        "INSERT INTO order_events(sid,order_id,at,from_status,to_status,note) VALUES ($1,$2,now(),$3,'resulted',$4)",
        [sid, order.id, order.status, `result ${body.externalId} delivered to the EHR as ${reportId(rid)}`],
      );
    }
  }

  async simulate(sid: string, kind: string, orderId?: string | null) {
    const send = async (labCode: string, payload: object, tamper = false) => {
      const raw = JSON.stringify(payload);
      const sig = signBody(labCode, raw);
      return this.ingest(sid, labCode, raw, tamper ? sig.slice(0, -4) + '0000' : sig);
    };
    if (kind === 'UNKNOWN_ORDER') {
      const lab = LABS[0];
      const hint = orderId ? (await this.orders.get(sid, orderId)).patientId : 'P-001';
      const ref = `${lab.code}-${900000 + Math.floor(Math.random() * 99999)}`;
      return send(lab.code, resultPayload(lab, ref, hint, 1));
    }
    if (!orderId) throw new DomainError('ORDER_REQUIRED', 'choose an order first');
    const o = await this.orders.get(sid, orderId);
    if (!o.labRef) throw new DomainError('NOT_SUBMITTED', 'this order has not been accepted by a lab yet');
    const lab = labByCode(o.labCode)!;
    const payload = resultPayload(lab, o.labRef, o.patientId, o.labRef.length + o.id.length);
    if (kind === 'BAD_SIGNATURE') return send(lab.code, payload, true);
    const first = await send(lab.code, payload);
    if (kind === 'DUPLICATE') {
      const second = await send(lab.code, payload);
      return { ...second, outcome: `delivered twice. 1st: ${first.outcome}. 2nd: ${second.outcome}` };
    }
    return first;
  }

  async list(sid: string) {
    const rows = await this.db.q('SELECT * FROM results WHERE sid=$1 ORDER BY received_at DESC, id DESC', [sid]);
    return rows.map((r) => mapResult(r));
  }

  async webhookLog(sid: string) {
    const rows = await this.db.q('SELECT * FROM webhook_log WHERE sid=$1 ORDER BY seq DESC LIMIT 60', [sid]);
    return rows.map((r) => ({
      id: String(r.seq), at: r.at.toISOString(), labCode: r.lab_code, externalId: r.external_id,
      httpStatus: r.http_status, outcome: r.outcome,
    }));
  }

  async ehrReports(sid: string, patientId?: string | null) {
    const rows = await this.db.q(
      `SELECT e.*, p.name AS patient_name FROM ehr_reports e JOIN patients p ON p.sid=e.sid AND p.id=e.patient_id
       WHERE e.sid=$1 AND ($2::text IS NULL OR e.patient_id=$2) ORDER BY e.delivered_at DESC, e.id DESC`,
      [sid, patientId ?? null],
    );
    return rows.map((r) => ({
      id: r.id, patientId: r.patient_id, patientName: r.patient_name, orderId: r.order_id,
      resultId: r.result_id, deliveredAt: r.delivered_at.toISOString(), report: JSON.stringify(inReportOrder(r.report), null, 2),
    }));
  }

  async reconciliation(sid: string, days: number) {
    const stale = (await this.orders.list(sid)).filter(
      (o) => (o.status === 'accepted' || o.status === 'submitted') && o.ageDays >= days,
    );
    const orphans = await this.db.q('SELECT * FROM results WHERE sid=$1 AND order_id IS NULL ORDER BY received_at DESC', [sid]);
    const withHints = [];
    for (const r of orphans) {
      const cand = await this.db.q(
        `SELECT id FROM orders WHERE sid=$1 AND patient_id=$2 AND lab_code=$3 AND status IN ('submitted','accepted') ORDER BY created_at LIMIT 1`,
        [sid, r.patient_hint, r.lab_code],
      );
      withHints.push(mapResult(r, cand[0]?.id));
    }
    return { staleDays: days, staleOrders: stale, orphanResults: withHints };
  }

  async repairOrphan(sid: string, resultId: string, orderId: string) {
    await this.db.tx(async (c) => {
      const r = (await c.query('SELECT * FROM results WHERE sid=$1 AND id=$2 FOR UPDATE', [sid, resultId])).rows[0];
      if (!r) throw new DomainError('NOT_FOUND', `result ${resultId} not found`);
      if (r.order_id) return;
      const o = (await c.query('SELECT * FROM orders WHERE sid=$1 AND id=$2 FOR UPDATE', [sid, orderId])).rows[0];
      if (!o) throw new DomainError('NOT_FOUND', `order ${orderId} not found`);
      if (o.lab_code !== r.lab_code) throw new DomainError('LAB_MISMATCH', 'the result and the order come from different labs');
      if (o.status === 'resulted') throw new DomainError('ALREADY_RESULTED', 'that order already has a result');
      await c.query('UPDATE results SET order_id=$3 WHERE sid=$1 AND id=$2', [sid, resultId, orderId]);
      await this.deliver(c, sid, o, resultId, r.payload);
      await c.query(
        'INSERT INTO webhook_log(sid,at,lab_code,external_id,http_status,outcome) VALUES ($1,now(),$2,$3,200,$4)',
        [sid, r.lab_code, r.external_id, `repair: linked to ${orderId} by an operator`],
      );
    });
    return (await this.list(sid)).find((x) => x.id === resultId)!;
  }

  async repairStale(sid: string, orderId: string) {
    const o = await this.orders.get(sid, orderId);
    if (!o.labRef) throw new DomainError('NOT_SUBMITTED', 'this order has no lab reference yet');
    const lab = labByCode(o.labCode)!;
    const raw = JSON.stringify(resultPayload(lab, o.labRef, o.patientId, o.labRef.length + o.id.length));
    await this.ingest(sid, lab.code, raw, signBody(lab.code, raw));
    return this.orders.get(sid, orderId);
  }
}

import { readFileSync } from 'fs';
import { join } from 'path';
import Ajv from 'ajv';
import request from 'supertest';
import { NestExpressApplication } from '@nestjs/platform-express';
import { LABS, resultPayload, signBody } from '../src/labs';
import { boot, data, gql, newSid } from './helpers';

let app: NestExpressApplication;
beforeAll(async () => { app = await boot(); });
afterAll(async () => { await app.close(); });

const PLACE = `mutation($p: ID!, $l: String!, $k: String!) { placeOrder(patientId: $p, labCode: $l, idempotencyKey: $k) {
  replayed order { id status attempts outboxStatus lastError labRef events { to note } } } }`;
const CONSENT = `mutation($p: ID!) { recordConsent(patientId: $p, educationViewed: true, signedBy: "Test Signer") { id consentedAt } }`;

async function postWebhook(sid: string, labCode: string, body: string, sig: string) {
  return request(app.getHttpServer())
    .post('/webhooks/lab')
    .set('x-demo-session', sid)
    .set('x-lab-code', labCode)
    .set('x-lab-signature', sig)
    .set('content-type', 'application/json')
    .send(body);
}

describe('triage worklist', () => {
  it('returns 40 seeded patients, each with at least one reason', async () => {
    const d = await data(app, newSid(), '{ patients { id name reasons { code text } consentedAt } }');
    expect(d.patients).toHaveLength(40);
    for (const p of d.patients) {
      expect(p.reasons.length).toBeGreaterThan(0);
      expect(p.reasons[0].text).toContain('invented');
    }
    expect(d.patients.filter((p: any) => !p.consentedAt)).toHaveLength(15);
  });

  it('seeds 3 labs and 25 orders in the state machine', async () => {
    const d = await data(app, newSid(), '{ labs { code } orders { id status events { to } } }');
    expect(d.labs).toHaveLength(3);
    expect(d.orders).toHaveLength(25);
    expect(new Set(d.orders.map((o: any) => o.status))).toEqual(new Set(['resulted', 'accepted', 'consented']));
  });
});

describe('smart order', () => {
  it('is rejected before consent is recorded', async () => {
    const r = await gql(app, newSid(), PLACE, { p: 'P-030', l: 'QF', k: 'k-1' });
    expect(r.errors?.[0].extensions?.code).toBe('CONSENT_REQUIRED');
  });

  it('refuses consent without the education page', async () => {
    const r = await gql(app, newSid(), 'mutation { recordConsent(patientId: "P-030", educationViewed: false, signedBy: "X") { id } }');
    expect(r.errors?.[0].extensions?.code).toBe('EDUCATION_REQUIRED');
  });

  it('returns the same order id for a resubmit with the same key, even concurrently', async () => {
    const sid = newSid();
    await data(app, sid, CONSENT, { p: 'P-030' });
    const [a, b, c] = await Promise.all([1, 2, 3].map(() => data(app, sid, PLACE, { p: 'P-030', l: 'BM', k: 'same-key' })));
    const ids = new Set([a, b, c].map((x) => x.placeOrder.order.id));
    expect(ids.size).toBe(1);
    expect([a, b, c].filter((x) => !x.placeOrder.replayed)).toHaveLength(1);
    const again = await data(app, sid, PLACE, { p: 'P-030', l: 'BM', k: 'same-key' });
    expect(again.placeOrder.replayed).toBe(true);
    const list = await data(app, sid, '{ orders { id patientId } }');
    expect(list.orders.filter((o: any) => o.patientId === 'P-030')).toHaveLength(1);
    expect(list.orders).toHaveLength(26);
  });

  it('retries with backoff when the lab API fails once, then is accepted', async () => {
    const sid = newSid();
    await data(app, sid, CONSENT, { p: 'P-031' });
    await data(app, sid, 'mutation { armLabFault(count: 1) { labFailNext } }');
    const d = await data(app, sid, PLACE, { p: 'P-031', l: 'TM', k: 'k-retry' });
    expect(d.placeOrder.order.status).toBe('accepted');
    expect(d.placeOrder.order.attempts).toBe(2);
    expect(d.placeOrder.order.events.map((e: any) => e.note).join('|')).toContain('timed out');
  });

  it('dead-letters after three failures and Retry sends it once', async () => {
    const sid = newSid();
    await data(app, sid, CONSENT, { p: 'P-032' });
    await data(app, sid, 'mutation { armLabFault(count: 3) { labFailNext } }');
    const d = await data(app, sid, PLACE, { p: 'P-032', l: 'QF', k: 'k-dead' });
    expect(d.placeOrder.order.status).toBe('consented');
    expect(d.placeOrder.order.outboxStatus).toBe('dead');
    const id = d.placeOrder.order.id;
    const retry = `mutation($id: ID!) { retryOrder(orderId: $id) { id } }`;
    await Promise.all([data(app, sid, retry, { id }), data(app, sid, retry, { id })]);
    const o = (await data(app, sid, 'query($id: ID!) { order(id: $id) { status outboxStatus attempts events { note } } }', { id })).order;
    expect(o.status).toBe('accepted');
    expect(o.outboxStatus).toBe('sent');
    expect(o.attempts).toBe(4);
    expect(o.events.filter((e: any) => e.note.startsWith('sent to'))).toHaveLength(1);
  });
});

describe('lab webhook and results', () => {
  const ORDER = 'ORD-1012';
  const payloadFor = async (sid: string) => {
    const o = (await data(app, sid, '{ order(id: "ORD-1012") { labRef labCode patientId status } }')).order;
    const lab = LABS.find((l) => l.code === o.labCode)!;
    return { o, lab, raw: JSON.stringify(resultPayload(lab, o.labRef, o.patientId, 7)) };
  };

  it('gives a duplicate webhook one result and one EHR report', async () => {
    const sid = newSid();
    const { o, lab, raw } = await payloadFor(sid);
    expect(o.status).toBe('accepted');
    const sig = signBody(lab.code, raw);
    const first = await postWebhook(sid, lab.code, raw, sig);
    const second = await postWebhook(sid, lab.code, raw, sig);
    expect(first.status).toBe(200);
    expect(first.body.matched).toBe(true);
    expect(second.status).toBe(200);
    expect(second.body.duplicate).toBe(true);
    const d = await data(app, sid, '{ results { orderId } ehrReports { orderId } order(id: "ORD-1012") { status } }');
    expect(d.results.filter((r: any) => r.orderId === ORDER)).toHaveLength(1);
    expect(d.ehrReports.filter((r: any) => r.orderId === ORDER)).toHaveLength(1);
    expect(d.order.status).toBe('resulted');
  });

  it('gives a bad signature 401 and stores nothing', async () => {
    const sid = newSid();
    const { lab, raw } = await payloadFor(sid);
    const before = (await data(app, sid, '{ results { id } }')).results.length;
    const r = await postWebhook(sid, lab.code, raw, signBody(lab.code, raw + ' '));
    expect(r.status).toBe(401);
    const after = await data(app, sid, '{ results { id } webhookLog { httpStatus } }');
    expect(after.results).toHaveLength(before);
    expect(after.webhookLog[0].httpStatus).toBe(401);
    expect((await postWebhook(sid, lab.code, raw, '')).status).toBe(401);
  });

  it('simulates the same faults from the desk', async () => {
    const sid = newSid();
    const sim = 'mutation($k: WebhookKind!, $o: ID) { simulateLabWebhook(kind: $k, orderId: $o) { httpStatus duplicate matched } }';
    expect((await data(app, sid, sim, { k: 'BAD_SIGNATURE', o: ORDER })).simulateLabWebhook.httpStatus).toBe(401);
    const dup = (await data(app, sid, sim, { k: 'DUPLICATE', o: ORDER })).simulateLabWebhook;
    expect(dup.duplicate).toBe(true);
    const unk = (await data(app, sid, sim, { k: 'UNKNOWN_ORDER', o: ORDER })).simulateLabWebhook;
    expect(unk.matched).toBe(false);
    const rec = (await data(app, sid, '{ reconciliation { orphanResults { id } } }')).reconciliation;
    expect(rec.orphanResults).toHaveLength(2);
  });

  it('lists the orphan result in reconciliation and Repair links it', async () => {
    const sid = newSid();
    const rec = (await data(app, sid, '{ reconciliation { orphanResults { id matched suggestedOrderId labRef } } }')).reconciliation;
    expect(rec.orphanResults).toHaveLength(1);
    const orphan = rec.orphanResults[0];
    expect(orphan.matched).toBe(false);
    expect(orphan.suggestedOrderId).toBe('ORD-1013');
    const fix = `mutation($r: ID!, $o: ID!) { repairOrphan(resultId: $r, orderId: $o) { matched orderId } }`;
    const done = await data(app, sid, fix, { r: orphan.id, o: orphan.suggestedOrderId });
    expect(done.repairOrphan).toEqual({ matched: true, orderId: 'ORD-1013' });
    await data(app, sid, fix, { r: orphan.id, o: orphan.suggestedOrderId });
    const after = await data(app, sid, '{ reconciliation { orphanResults { id } } order(id: "ORD-1013") { status } ehrReports(patientId: "P-014") { orderId } }');
    expect(after.reconciliation.orphanResults).toHaveLength(0);
    expect(after.order.status).toBe('resulted');
    expect(after.ehrReports).toHaveLength(1);
  });

  it('lists orders with no result after N days and Repair re-requests the result', async () => {
    const sid = newSid();
    const q = '{ reconciliation(days: 5) { staleDays staleOrders { id ageDays status } } }';
    const stale = (await data(app, sid, q)).reconciliation.staleOrders;
    expect(stale.map((o: any) => o.id).sort()).toEqual(['ORD-1019', 'ORD-1020', 'ORD-1021']);
    const fixed = await data(app, sid, 'mutation { repairStale(orderId: "ORD-1019") { status } }');
    expect(fixed.repairStale.status).toBe('resulted');
    expect((await data(app, sid, q)).reconciliation.staleOrders).toHaveLength(2);
    expect((await data(app, sid, '{ reconciliation(days: 20) { staleOrders { id } } }')).reconciliation.staleOrders).toHaveLength(0);
  });
});

describe('FHIR DiagnosticReport', () => {
  const schema = JSON.parse(readFileSync(join(__dirname, '..', 'src', 'fhir', 'fhir.schema.json'), 'utf8'));
  delete schema.$schema;
  delete schema.id;
  const ajv = new Ajv({ strict: false, validateFormats: false, unicodeRegExp: false, allErrors: true });
  ajv.addSchema(schema, 'fhir');
  const validate = () => ajv.getSchema('fhir#/definitions/DiagnosticReport')!;

  it('validates every delivered report against the vendored HL7 FHIR R4 schema', async () => {
    const sid = newSid();
    await data(app, sid, 'mutation { simulateLabWebhook(kind: RESULT, orderId: "ORD-1012") { httpStatus } }');
    const reports = (await data(app, sid, '{ ehrReports { id report } }')).ehrReports;
    expect(reports.length).toBe(13);
    const v = validate();
    for (const r of reports) {
      const doc = JSON.parse(r.report);
      expect(doc.resourceType).toBe('DiagnosticReport');
      expect(v(doc)).toBe(true);
    }
  });

  it('rejects a malformed report (the validator can fail)', () => {
    const v = validate();
    expect(v({ resourceType: 'DiagnosticReport', status: 'not-a-status', code: { text: 'x' } })).toBe(false);
    expect(v({ resourceType: 'DiagnosticReport', status: 'final' })).toBe(false);
    expect(v({ resourceType: 'DiagnosticReport', code: { text: 'x' }, notAField: 1 })).toBe(false);
    expect(v({ resourceType: 'DiagnosticReport', code: { text: 'x' }, status: 'final' })).toBe(true);
  });
});

describe('sessions', () => {
  it('keeps visitors isolated and Reset restores the seed', async () => {
    const a = newSid();
    const b = newSid();
    await data(app, a, CONSENT, { p: 'P-030' });
    await data(app, a, PLACE, { p: 'P-030', l: 'QF', k: 'iso' });
    expect((await data(app, a, '{ orders { id } }')).orders).toHaveLength(26);
    expect((await data(app, b, '{ orders { id } }')).orders).toHaveLength(25);
    await data(app, a, 'mutation { resetSession { sid } }');
    expect((await data(app, a, '{ orders { id } }')).orders).toHaveLength(25);
    expect((await data(app, a, '{ patient(id: "P-030") { consentedAt } }')).patient.consentedAt).toBeNull();
  });
});

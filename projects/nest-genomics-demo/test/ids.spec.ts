import { NestExpressApplication } from '@nestjs/platform-express';
import * as fhir from '../src/fhir';
import { boot, data, newSid } from './helpers';

let app: NestExpressApplication;
beforeAll(async () => { app = await boot(); });
afterAll(async () => { await app.close(); });

const PLACE = `mutation($p: ID!, $l: String!, $k: String!) { placeOrder(patientId: $p, labCode: $l, idempotencyKey: $k) {
  replayed order { id status } } }`;
const CONSENT = `mutation($p: ID!) { recordConsent(patientId: $p, educationViewed: true, signedBy: "Test Signer") { id consentedAt } }`;

describe('one id format per kind', () => {
  const ORD = /^ORD-\d{4}$/;
  const RS = /^RS-\d{4}$/;

  it('numbers new orders after the seeded ones, with no gaps, even concurrently', async () => {
    const sid = newSid();
    await Promise.all(['P-028', 'P-029', 'P-030'].map((p) => data(app, sid, CONSENT, { p })));
    const placed = await Promise.all(
      ['P-028', 'P-029', 'P-030'].map((p, i) => data(app, sid, PLACE, { p, l: 'QF', k: `fmt-${i}` })),
    );
    const ids = placed.map((x) => x.placeOrder.order.id).sort();
    expect(ids).toEqual(['ORD-1025', 'ORD-1026', 'ORD-1027']);
    const all = (await data(app, sid, '{ orders { id } }')).orders.map((o: any) => o.id);
    expect(all.every((id: string) => ORD.test(id))).toBe(true);
    expect(all[0]).toBe('ORD-1027');
  });

  it('gives the seeded orphan, delivered and simulated results one RS-nnnn format', async () => {
    const sid = newSid();
    const sim = 'mutation($k: WebhookKind!, $o: ID) { simulateLabWebhook(kind: $k, orderId: $o) { httpStatus } }';
    await data(app, sid, sim, { k: 'RESULT', o: 'ORD-1012' });
    await data(app, sid, sim, { k: 'UNKNOWN_ORDER', o: 'ORD-1012' });
    const d = await data(app, sid, '{ results { id labRef } ehrReports { id } }');
    expect(d.results.every((r: any) => RS.test(r.id))).toBe(true);
    expect(d.results.map((r: any) => r.id).sort().slice(-3)).toEqual(['RS-0013', 'RS-0014', 'RS-0015']);
    expect(d.ehrReports.every((r: any) => /^dr-rs-\d{4}$/.test(r.id))).toBe(true);
    expect(d.results.every((r: any) => /^[A-Z]{2}-\d{6}$/.test(r.labRef))).toBe(true);
  });

  it('does not burn a result id on a duplicate webhook', async () => {
    const sid = newSid();
    const sim = 'mutation($k: WebhookKind!, $o: ID) { simulateLabWebhook(kind: $k, orderId: $o) { httpStatus } }';
    await data(app, sid, sim, { k: 'DUPLICATE', o: 'ORD-1012' });
    await data(app, sid, sim, { k: 'UNKNOWN_ORDER', o: 'ORD-1012' });
    const ids = (await data(app, sid, '{ results { id } }')).results.map((r: any) => r.id).sort();
    expect(ids.slice(-3)).toEqual(['RS-0013', 'RS-0014', 'RS-0015']);
  });
});

describe('first delivery is not slow', () => {
  it('compiles the FHIR validator at boot, not on the first delivered result', () => {
    const ready = (fhir as Record<string, unknown>).fhirValidatorReady as (() => boolean) | undefined;
    expect(ready?.()).toBe(true);
  });
});

describe('EHR pane', () => {
  it('shows each DiagnosticReport with resourceType and id first, as FHIR documents are written', async () => {
    const reports = (await data(app, newSid(), '{ ehrReports { report } }')).ehrReports;
    for (const r of reports) {
      expect(Object.keys(JSON.parse(r.report)).slice(0, 2)).toEqual(['resourceType', 'id']);
    }
  });
});

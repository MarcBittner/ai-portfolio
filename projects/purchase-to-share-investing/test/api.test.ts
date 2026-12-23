import request from 'supertest';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { createApp, sign } from '../server/app';
import { cleanDescriptor, matchBrand, microShares } from '../server/catalog';
import { connect, type Store } from '../server/db';
import { workOne, MAX_RECEIVES } from '../server/pipeline';

let store: Store;
let app: ReturnType<typeof createApp>;
let clock = Date.now();
const opt = { now: () => new Date((clock += 5)), retryMs: 1000 };
const secrets = { session: 's'.repeat(32), webhook: 'w'.repeat(32) };

beforeAll(async () => {
  store = await connect(process.env.MONGO_URL ?? 'mongodb://127.0.0.1:27017', `test-${process.pid}`);
  app = createApp(store, opt, secrets);
});
afterAll(async () => {
  await store.db.dropDatabase();
  await store.close();
});

async function visitor() {
  const { body } = await request(app).post('/api/session').expect(201);
  const auth = { authorization: `Bearer ${body.token}` };
  const id = String(body.token).split('.')[0]!;
  const api = {
    id,
    auth,
    state: async () => (await request(app).get('/api/me/state').set(auth).expect(200)).body,
    buy: (kind: string) => request(app).post('/api/me/sandbox/purchase').set(auth).send({ kind }),
    broker: (mode: string) => request(app).post('/api/me/broker').set(auth).send({ mode }).expect(200),
    drain: async () => {
      for (let i = 0; i < 20; i++) {
        while (await workOne(store, opt, id));
        clock += 10_000;
      }
    },
  };
  return api;
}

const orders = (accountId: string) => store.brokerOrders.countDocuments({ accountId });

describe('shop names on a card statement', () => {
  it('strips processor prefixes and store numbers', () => {
    expect(cleanDescriptor('SQ *BLUEBIRD COFFEE #0212')).toBe('BLUEBIRD COFFEE');
    expect(matchBrand('NORTHMART SUPERCENTER 4411')?.id).toBe('northmart');
    expect(matchBrand('MTRLINE 88 SPRINGFIELD')).toBeUndefined();
  });
  it('rounds share amounts down', () => {
    expect(microShares(100, 4825)).toBe(20725);
  });
});

describe('purchase to shares', () => {
  it('turns a purchase into one buy, one ledger entry and a holding', async () => {
    const v = await visitor();
    const before = await orders(v.id);
    await v.buy('coffee').expect(202);
    await v.drain();
    const s = await v.state();
    expect(await orders(v.id)).toBe(before + 1);
    expect(s.purchases[0]).toMatchObject({ status: 'invested', shop: 'Bluebird Coffee' });
    expect(s.holdings.find((h: { ticker: string }) => h.ticker === 'BLBD').investedCents).toBe(300);
    expect(s.reconciliation.ok).toBe(true);
  });

  it('ignores the same bank transaction sent twice', async () => {
    const v = await visitor();
    await v.buy('stream').expect(202);
    const again = await v.buy('resend').expect(202);
    expect(again.body.duplicate).toBe(true);
    await v.drain();
    expect(await orders(v.id)).toBe(5);
  });

  it('refuses a purchase with a bad signature and saves nothing', async () => {
    const v = await visitor();
    await v.buy('forged').expect(401);
    expect((await v.state()).purchases).toHaveLength(4);
  });

  it('accepts a correctly signed webhook and checks its fields', async () => {
    const v = await visitor();
    const send = (event: object) => {
      const raw = JSON.stringify(event);
      return request(app).post('/api/webhooks/card').set('x-signature', sign(raw, secrets.webhook)).set('content-type', 'application/json').send(raw);
    };
    await send({ accountId: v.id, bankTxnId: 'b-1', descriptor: 'STREAMLY', amountCents: 999 }).expect(202);
    await send({ accountId: v.id, bankTxnId: 'b-2', descriptor: 'STREAMLY', amountCents: -1 }).expect(422);
    await send({ accountId: 'nobody', bankTxnId: 'b-3', descriptor: 'STREAMLY', amountCents: 5 }).expect(404);
  });

  it('keeps one visitor out of another', async () => {
    await request(app).get('/api/me/state').expect(401);
    const v = await visitor();
    await request(app).get('/api/me/state').set({ authorization: `Bearer ${v.id}.forged` }).expect(401);
  });

  it('gives up after the retry limit, then buys once on replay', async () => {
    const v = await visitor();
    await v.broker('down');
    await v.buy('coffee').expect(202);
    await v.drain();
    let p = (await v.state()).purchases[0];
    expect(p.status).toBe('failed');
    expect(p.trail.filter((t: { step: string }) => t.step.startsWith('Try'))).toHaveLength(MAX_RECEIVES);
    await v.broker('up');
    await request(app).post(`/api/me/purchases/${p.id}/replay`).set(v.auth).send({}).expect(202);
    await request(app).post(`/api/me/purchases/${p.id}/replay`).set(v.auth).send({}).expect(409);
    await v.drain();
    p = (await v.state()).purchases[0];
    expect(p.status).toBe('invested');
    expect(await orders(v.id)).toBe(5);
  });

  it('does not buy twice when the broker reply is lost', async () => {
    const v = await visitor();
    await v.broker('lost-reply');
    await v.buy('coffee').expect(202);
    await workOne(store, opt, v.id);
    expect((await v.state()).reconciliation).toMatchObject({ ok: false, brokerOrders: 5, ledgerEntries: 4 });
    await v.drain();
    expect((await v.state()).reconciliation).toMatchObject({ ok: true, brokerOrders: 5, ledgerEntries: 5 });
  });

  it('asks about an unknown shop name and remembers the answer', async () => {
    const v = await visitor();
    await v.buy('fuel').expect(202);
    await v.drain();
    const p = (await v.state()).purchases[0];
    expect(p.status).toBe('needs-match');
    await request(app).post(`/api/me/purchases/${p.id}/replay`).set(v.auth).send({ brandId: 'motorline' }).expect(202);
    await v.buy('fuel').expect(202);
    await v.drain();
    const s = await v.state();
    expect(s.purchases.slice(0, 2).map((x: { status: string }) => x.status)).toEqual(['invested', 'invested']);
  });

  it('respects a paused shop, the chosen amount and the monthly limit', async () => {
    const v = await visitor();
    const rule = (amountCents: number, paused: boolean) =>
      request(app).put('/api/me/rules/bluebird').set(v.auth).send({ amountCents, paused });
    await rule(1000, true).expect(200);
    await v.buy('coffee').expect(202);
    await v.drain();
    expect((await v.state()).purchases[0].note).toContain('paused');
    await rule(500, false).expect(200);
    await request(app).put('/api/me/cap').set(v.auth).send({ monthlyCapCents: 500 }).expect(200);
    await v.buy('coffee').expect(202);
    await v.drain();
    expect((await v.state()).purchases[0].note).toBe('Monthly limit reached');
    await rule(300, false).expect(422);
  });
});

import { readFileSync } from 'node:fs';
import Fastify from 'fastify';
import { Engine, type CampaignRequest, type ProofEvent } from './engine.js';
import { DAYPARTS, SCREENS, STORES, VENDORS, ZONES, type Daypart } from './network.js';

const daypartSchema = { type: 'string', enum: [...DAYPARTS] };

export const campaignSchema = {
  type: 'object',
  additionalProperties: false,
  required: ['advertiser', 'category', 'spotSeconds', 'region', 'zone', 'dayparts', 'goal', 'exclusive'],
  properties: {
    advertiser: { type: 'string', minLength: 1, maxLength: 40 },
    category: { type: 'string', minLength: 1, maxLength: 20 },
    spotSeconds: { type: 'integer', enum: [10, 15, 30] },
    region: { type: 'string', enum: ['all', 'north', 'south'] },
    zone: { type: 'string', enum: [...ZONES] },
    dayparts: { type: 'array', items: daypartSchema, minItems: 1, uniqueItems: true },
    goal: {
      type: 'object',
      oneOf: [
        {
          type: 'object', additionalProperties: false, required: ['type', 'percent'],
          properties: { type: { const: 'share_of_loop' }, percent: { type: 'integer', minimum: 1, maximum: 100 } },
        },
        {
          type: 'object', additionalProperties: false, required: ['type', 'perDaypart'],
          properties: { type: { const: 'plays' }, perDaypart: { type: 'integer', minimum: 1, maximum: 2000 } },
        },
      ],
    },
    exclusive: { type: 'boolean' },
  },
};

export const proofSchema = {
  type: 'object',
  additionalProperties: false,
  required: ['eventId', 'screenId', 'campaignId', 'daypart', 'plays'],
  properties: {
    eventId: { type: 'string', minLength: 1, maxLength: 80 },
    screenId: { type: 'string', maxLength: 40 },
    campaignId: { type: 'string', maxLength: 10 },
    daypart: daypartSchema,
    plays: { type: 'integer', minimum: 1 },
  },
};

const vendorParams = {
  type: 'object',
  properties: { vendorId: { type: 'string', enum: VENDORS.map((v) => v.vendorId) } },
};

const asset = (name: string) => readFileSync(new URL(`../web/${name}`, import.meta.url));

export function buildApp() {
  // Visitors share one in-memory day; the reset button restores it.
  let engine = Engine.seeded();
  const app = Fastify({ bodyLimit: 16 * 1024, ajv: { customOptions: { removeAdditional: false, coerceTypes: false } } });

  app.setErrorHandler((err: Error & { statusCode?: number }, _req, reply) => {
    reply.code(err.statusCode ?? 409).send({ error: err.message });
  });

  for (const [path, file, type] of [
    ['/', 'index.html', 'text/html; charset=utf-8'],
    ['/app.js', 'app.js', 'text/javascript'],
    ['/style.css', 'style.css', 'text/css'],
  ] as const) {
    const body = asset(file);
    app.get(path, (_req, reply) => reply.type(type).send(body));
  }

  const state = () => ({
    nextDaypart: engine.nextDaypart,
    stores: STORES,
    screens: SCREENS,
    offline: [...engine.offline],
    pacing: engine.pacing(),
    notes: engine.notes,
  });

  app.get('/health', () => ({ ok: true }));
  app.get('/api/state', state);
  app.post('/api/reset', () => {
    engine = Engine.seeded();
    return state();
  });
  app.post<{ Body: CampaignRequest }>('/api/avails', { schema: { body: campaignSchema } }, (req) => engine.avails(req.body));
  app.post<{ Body: CampaignRequest }>('/api/campaigns', { schema: { body: campaignSchema } }, (req, reply) => {
    if (engine.campaigns.length >= 20) throw new Error('booking limit reached: press Reset demo day');
    reply.code(201);
    return engine.book(req.body);
  });
  app.get<{ Querystring: { screenId: string; daypart: Daypart } }>(
    '/api/loop',
    { schema: { querystring: { type: 'object', required: ['screenId', 'daypart'], properties: { screenId: { type: 'string' }, daypart: daypartSchema } } } },
    (req) => engine.loop(req.query.screenId, req.query.daypart),
  );
  app.post<{ Body: { screenId: string; offline: boolean } }>(
    '/api/screens/offline',
    { schema: { body: { type: 'object', required: ['screenId', 'offline'], properties: { screenId: { type: 'string' }, offline: { type: 'boolean' } } } } },
    (req) => {
      engine.setOffline(req.body.screenId, req.body.offline);
      return state();
    },
  );
  app.post('/api/day/next', () => {
    engine.playNext();
    return state();
  });

  app.get('/api/contract', () => ({
    deliveryIntent: 'GET /vendor/:vendorId/delivery-intent?daypart=',
    proofOfPlay: { request: 'POST /vendor/:vendorId/proof-of-play', body: proofSchema, idempotency: 'vendorId + eventId' },
    capacity: VENDORS,
  }));
  app.get<{ Params: { vendorId: string }; Querystring: { daypart: Daypart } }>(
    '/vendor/:vendorId/delivery-intent',
    { schema: { params: vendorParams, querystring: { type: 'object', required: ['daypart'], properties: { daypart: daypartSchema } } } },
    (req) => engine.deliveryIntent(req.params.vendorId, req.query.daypart),
  );
  app.post<{ Params: { vendorId: string }; Body: Omit<ProofEvent, 'vendorId'> }>(
    '/vendor/:vendorId/proof-of-play',
    { schema: { params: vendorParams, body: proofSchema } },
    (req, reply) => {
      const result = engine.recordProof({ ...req.body, vendorId: req.params.vendorId });
      reply.code(result === 'accepted' ? 201 : 200);
      return { result };
    },
  );

  return app;
}

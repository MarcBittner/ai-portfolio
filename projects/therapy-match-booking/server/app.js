import express from 'express';
import { randomUUID } from 'node:crypto';
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { CONCERNS, LANGUAGES, PROVIDERS, SAMPLE_MEMBERS, STATES, TIMES } from './data.js';
import { eligibilityClient } from './eligibility.js';
import { insurer } from './insurer.js';
import { match, slotsFor } from './matching.js';
import { openapi } from './openapi.js';

const LIMIT = 500;

class ApiError extends Error {
  constructor(status, message, field) {
    super(message);
    Object.assign(this, { status, field });
  }
}

function need(ok, field, message) {
  if (!ok) throw new ApiError(400, message, field);
}

// Express 4 does not catch a rejected async handler.
const wrap = (fn) => (req, res, next) => fn(req, res).catch(next);

const cap = (map) => { if (map.size > LIMIT) map.delete(map.keys().next().value); };

export function createApp({ port, partnerUrl, backoffMs } = {}) {
  const checks = new Map();
  const bookings = new Map();
  const taken = new Set();
  const keys = new Map();
  let calls = [];

  const log = (entry) => { calls = [{ at: new Date().toISOString(), ...entry }, ...calls].slice(0, 30); };
  const checkCoverage = eligibilityClient({
    baseUrl: partnerUrl || `http://127.0.0.1:${port}`, log, backoffMs,
  });
  const found = (map, id, what) => {
    const value = map.get(id);
    if (!value) throw new ApiError(404, `${what} not found. It may have been cleared by a reset.`);
    return value;
  };

  const app = express();
  app.use(express.json({ limit: '10kb' }));
  app.use(insurer());

  app.get('/health', (_req, res) => res.json({ ok: true }));
  app.get('/api/openapi.json', (_req, res) => res.json(openapi));
  app.get('/api/options', (_req, res) => res.json({
    states: STATES, concerns: CONCERNS, times: TIMES, languages: LANGUAGES, sampleMembers: SAMPLE_MEMBERS,
  }));

  app.post('/api/eligibility', wrap(async (req, res) => {
    const { memberId, state, simulateOutage } = req.body ?? {};
    need(/^MBR-\d{4}$/.test(memberId), 'memberId', 'Member ID looks like MBR-1001.');
    need(Object.hasOwn(STATES, state), 'state', 'Choose the state you live in.');
    const coverage = await checkCoverage(memberId, { simulate: simulateOutage ? 'outage' : undefined });
    if (coverage.status === 'unknown_member') throw new ApiError(422, 'The insurer has no member with that ID.', 'memberId');
    const check = { id: randomUUID(), memberId, state, coverage };
    checks.set(check.id, check);
    cap(checks);
    res.status(201).json(check);
  }));

  app.post('/api/matches', (req, res) => {
    const { checkId, concerns, time = 'any', language = 'English' } = req.body ?? {};
    const check = found(checks, checkId, 'Coverage check');
    need(Array.isArray(concerns) && concerns.length && concerns.every((c) => CONCERNS.includes(c)), 'concerns', 'Pick at least one thing you want help with.');
    need(TIMES.includes(time), 'time', 'Unknown time of day.');
    need(LANGUAGES.includes(language), 'language', 'Unknown language.');
    res.json(match(PROVIDERS, { state: check.state, concerns, time, language }, taken));
  });

  app.post('/api/bookings', (req, res) => {
    const key = req.get('Idempotency-Key');
    need(key, 'Idempotency-Key', 'Send an Idempotency-Key header.');
    const { checkId, providerId, slotId } = req.body ?? {};
    const fingerprint = JSON.stringify([checkId, providerId, slotId]);
    const earlier = keys.get(key);
    if (earlier) {
      if (earlier.fingerprint !== fingerprint) throw new ApiError(422, 'That Idempotency-Key was used for a different booking.');
      return res.status(200).json({ ...bookings.get(earlier.bookingId), replayed: true });
    }
    const check = found(checks, checkId, 'Coverage check');
    const provider = PROVIDERS.find((p) => p.id === providerId);
    need(provider, 'providerId', 'Unknown therapist.');
    if (!provider.states.includes(check.state)) throw new ApiError(422, `${provider.name} is not licensed in ${STATES[check.state]}.`);
    if (taken.has(slotId)) throw new ApiError(409, 'Someone just booked that time. Pick another.');
    const slot = slotsFor(provider, taken).find((s) => s.id === slotId);
    need(slot, 'slotId', 'That time is not on the calendar.');
    const booking = {
      id: randomUUID().slice(0, 8), checkId, memberId: check.memberId, state: check.state,
      providerName: provider.name, date: slot.date, hour: slot.hour, slotId, coverage: check.coverage,
    };
    taken.add(slotId);
    bookings.set(booking.id, booking);
    keys.set(key, { fingerprint, bookingId: booking.id });
    cap(keys);
    res.status(201).json(booking);
  });

  app.post('/api/bookings/:id/verify', wrap(async (req, res) => {
    const booking = found(bookings, req.params.id, 'Booking');
    if (booking.coverage.status === 'pending') booking.coverage = await checkCoverage(booking.memberId);
    res.json(booking);
  }));

  app.get('/api/care-team', (_req, res) => res.json({ bookings: [...bookings.values()].reverse(), calls }));

  app.post('/api/reset', (_req, res) => {
    for (const store of [checks, bookings, taken, keys]) store.clear();
    calls = [];
    res.json({ ok: true });
  });

  app.use('/api', () => { throw new ApiError(404, 'No such endpoint.'); });

  const dist = fileURLToPath(new URL('../web/dist', import.meta.url));
  if (existsSync(dist)) app.use(express.static(dist));

  app.use((err, _req, res, _next) => {
    const status = err.status || 500;
    if (status === 500) console.error(err);
    res.status(status).json({ error: status === 500 ? 'Something went wrong.' : err.message, field: err.field });
  });
  return app;
}

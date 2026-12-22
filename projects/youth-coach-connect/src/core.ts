import { TOPICS, type CoachingRequest, type Health, type NewRequest, type Snapshot } from '../shared/types';

export const SLO_ERROR_RATE = 0.05;
const WINDOW = 20;
const URGENT = /\b(suicid\w*|kill myself|end my life|hurt(ing)? myself|self[- ]harm|don'?t want to (be here|live))\b/i;

export class ValidationError extends Error {}

export interface Desk {
  requests: CoachingRequest[];
  release: Health['release'];
  samples: { ok: boolean; ms: number }[];
  duplicatesStopped: number;
  log: Health['log'];
}

export const newDesk = (): Desk => ({ requests: [], release: '2.3.0', samples: [], duplicatesStopped: 0, log: [] });

function note(desk: Desk, text: string) {
  desk.log.unshift({ at: Date.now(), text });
  desk.log.length = Math.min(desk.log.length, 12);
}

export function validate(body: unknown): NewRequest {
  const b = (body ?? {}) as Record<string, unknown>;
  if (!TOPICS.includes(b.topic as never)) throw new ValidationError('Pick a topic.');
  const message = typeof b.message === 'string' ? b.message.trim() : '';
  if (!message || message.length > 500) throw new ValidationError('Write a message of 1 to 500 characters.');
  const language = typeof b.language === 'string' ? b.language : undefined;
  return { topic: b.topic as NewRequest['topic'], message, language };
}

// Release 2.4.0 matches by language and forgets that phones on the old app do not send one.
// The fault is deliberate: it is what the on-call walk-through detects and rolls back.
function matchByLanguage(input: NewRequest): string {
  return input.language!.toLowerCase();
}

export function submit(desk: Desk, key: string, body: unknown): { request: CoachingRequest; duplicate: boolean } {
  if (!key || key.length > 80) throw new ValidationError('Missing Idempotency-Key.');
  const existing = desk.requests.find((r) => r.key === key);
  if (existing) {
    existing.attempts += 1;
    desk.duplicatesStopped += 1;
    note(desk, `Retry of ${existing.id} matched its key. No second request.`);
    return { request: existing, duplicate: true };
  }
  const input = validate(body);
  if (desk.release === '2.4.0') matchByLanguage(input);
  const request: CoachingRequest = {
    ...input,
    id: `R-${101 + desk.requests.length}`,
    key,
    assignedTo: input.topic === 'Finding ongoing care' ? 'Care Navigator' : 'Coach',
    urgent: URGENT.test(input.message),
    attempts: 1,
    createdAt: Date.now(),
  };
  if (desk.requests.length >= 30) throw new ValidationError('This demo queue is full. Press Reset demo.');
  desk.requests.push(request);
  note(desk, `${request.id} created for the ${request.assignedTo}${request.urgent ? ', urgent' : ''}.`);
  return { request, duplicate: false };
}

export function reply(desk: Desk, id: string, body: unknown): CoachingRequest {
  const request = desk.requests.find((r) => r.id === id);
  const text = (body as { text?: unknown } | null)?.text;
  if (!request) throw new ValidationError('No such request.');
  if (typeof text !== 'string' || !text.trim() || text.length > 500) throw new ValidationError('Write a reply.');
  request.reply = text.trim();
  note(desk, `${id} answered.`);
  return request;
}

export function setRelease(desk: Desk, release: unknown) {
  if (release !== '2.3.0' && release !== '2.4.0') throw new ValidationError('Unknown release.');
  desk.release = release;
  if (release === '2.3.0') desk.samples = [];
  note(desk, release === '2.4.0' ? 'Release 2.4.0 turned on: match by language.' : 'Rolled back to 2.3.0.');
}

export function record(desk: Desk, ok: boolean, ms: number, detail?: string) {
  desk.samples.push({ ok, ms });
  if (desk.samples.length > WINDOW) desk.samples.shift();
  if (!ok) note(desk, `POST /api/requests 500 on ${desk.release}: ${detail}`);
}

export function health(desk: Desk): Health {
  const window = desk.samples.length;
  const errors = desk.samples.filter((s) => !s.ok).length;
  const times = desk.samples.map((s) => s.ms).sort((a, b) => a - b);
  const errorRate = window ? errors / window : 0;
  return {
    release: desk.release,
    window,
    errors,
    errorRate,
    p95Ms: window ? times[Math.ceil(window * 0.95) - 1] : 0,
    duplicatesStopped: desk.duplicatesStopped,
    alert: errorRate > SLO_ERROR_RATE,
    log: desk.log,
  };
}

export const snapshot = (desk: Desk): Snapshot => ({
  requests: [...desk.requests].sort((a, b) => Number(b.urgent) - Number(a.urgent) || a.createdAt - b.createdAt),
  health: health(desk),
});

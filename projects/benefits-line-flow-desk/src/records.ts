import { CLAIMS } from './claims.ts';
import { runCall, type CallResult, type Caller } from './engine.ts';
import type { Flow } from './flow.ts';
import { QUEUES, agentFor } from './routing.ts';

export interface ContactRecord {
  contactId: string;
  initiated: string;
  flowVersion: number;
  language: string;
  outcome: CallResult['outcome'];
  queueId?: string;
  agent?: string;
  queueSeconds: number;
  handleSeconds: number;
  abandoned: boolean;
  disposition?: string;
}

export function toRecord(r: CallResult, n: number, version: number, at: Date, abandoned = false): ContactRecord {
  const queued = r.outcome === 'queued';
  const queueSeconds = queued ? 20 + ((n * 37) % 160) : 0;
  return {
    contactId: `ct-${String(n).padStart(5, '0')}`,
    initiated: at.toISOString(),
    flowVersion: version,
    language: r.attributes.language ?? 'en',
    outcome: r.outcome,
    queueId: queued ? r.queueId : undefined,
    agent: queued && !abandoned ? agentFor(r.queueId!, n) : undefined,
    queueSeconds,
    handleSeconds: queued && !abandoned ? 180 + ((n * 53) % 300) : 0,
    abandoned: queued && abandoned,
  };
}

/** One invented morning of calls, run through the live flow. */
export async function seedRecords(flow: Flow, version: number): Promise<ContactRecord[]> {
  const out: ContactRecord[] = [];
  for (let i = 0; i < 120; i++) {
    const claim = CLAIMS[(i * 7) % CLAIMS.length];
    const caller: Caller = {
      phone: claim.phone,
      keys: [claim.language === 'es' ? '2' : '1', i % 5 === 0 ? '2' : '1'],
      system: i >= 70 && i < 82 ? 'slow' : 'up',
      open: true,
    };
    const at = new Date(Date.UTC(2026, 11, 21, 16, 0) + i * 100_000);
    out.push(toRecord(await runCall(flow, caller), i + 1, version, at, i % 13 === 4));
  }
  return out;
}

export function metrics(records: ContactRecord[]) {
  const avg = (xs: number[]) => (xs.length ? Math.round(xs.reduce((a, b) => a + b, 0) / xs.length) : 0);
  const share = (n: number) => (records.length ? Math.round((n / records.length) * 100) : 0);
  return {
    contacts: records.length,
    selfServicePct: share(records.filter((r) => r.outcome === 'self_service').length),
    cutOff: records.filter((r) => r.outcome === 'dropped').length,
    queues: QUEUES.map((q) => {
      const inQueue = records.filter((r) => r.queueId === q.id);
      const handled = inQueue.filter((r) => !r.abandoned);
      return {
        name: q.name,
        queued: inQueue.length,
        handled: handled.length,
        abandoned: inQueue.length - handled.length,
        avgQueueSeconds: avg(inQueue.map((r) => r.queueSeconds)),
        avgHandleSeconds: avg(handled.map((r) => r.handleSeconds)),
      };
    }),
  };
}

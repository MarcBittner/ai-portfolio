import { LiabilityApi, type ApiRequest, type Fixes, type LogEntry } from "./api.ts";
import { analyze, type Report } from "./analyze.ts";
import { INSTITUTIONS, SimulatedInstitutions, seeded, type Random } from "./institutions.ts";

export const REPLAY_REQUESTS = 30_000;
export const ARRIVALS_PER_SECOND = 150;
export const OUTAGE_STARTS_AT = 0.3;

function pickInstitution(random: Random): string {
  let roll = random();
  for (const i of INSTITUTIONS) {
    roll -= i.share;
    if (roll <= 0) return i.id;
  }
  return INSTITUTIONS[0]!.id;
}

/** Same seed, same traffic: a before/after comparison differs only by the fixes. */
export function traffic(count: number, seed = 7): ApiRequest[] {
  const random = seeded(seed);
  return Array.from({ length: count }, (_, n) => {
    const institution = pickInstitution(random);
    const write = random() < 0.3;
    return {
      id: `req_${String(n + 1).padStart(6, "0")}`,
      method: write ? "POST" : "GET",
      institution,
      accountId: `acc_${institution}_${Math.floor(random() * 800)}`,
      amountCents: write ? 2500 + Math.floor(random() * 60_000) : undefined,
      idempotencyKey: write ? `k${n + 1}` : undefined,
    };
  });
}

export function replay(fixes: Fixes, count = REPLAY_REQUESTS): Report {
  const upstream = new SimulatedInstitutions(seeded(11));
  const api = new LiabilityApi(upstream, fixes);
  const requests = traffic(count);
  const log: LogEntry[] = [];
  const started = performance.now();
  requests.forEach((req, n) => {
    upstream.outage = n >= count * OUTAGE_STARTS_AT;
    log.push(api.handle(req, (n * 1000) / ARRIVALS_PER_SECOND));
  });
  const wallMs = performance.now() - started;
  return analyze(log, (id) => upstream.debitCount(id), wallMs);
}

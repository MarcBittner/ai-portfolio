import { evening, WINDOW_SEC } from './traffic.js';
import { Limiter } from './limiter.js';

// The balance system behind the backend is a stand-in: so many checks at once, so long each.
export const BALANCE_SYSTEM = Object.freeze({ slots: 2, serviceMs: 130, giveUpMs: 4000, blockMs: 4 });
const BUCKET = 10;

const percentile = (sorted, p) => (sorted.length ? sorted[Math.min(sorted.length - 1, Math.ceil(p * sorted.length) - 1)] : null);

export function run(rules, traffic = evening()) {
  const limiter = new Limiter(rules);
  const free = new Array(BALANCE_SYSTEM.slots).fill(0);
  const tally = () => ({ sent: 0, answered: 0, blocked: 0, noAnswer: 0, byRule: { device: 0, range: 0, account: 0 }, ms: [] });
  const who = { bot: tally(), shopper: tally(), store: tally() };
  const buckets = Array.from({ length: WINDOW_SEC / BUCKET }, () => ({ botPassed: 0, botBlocked: 0, peopleAnswered: 0, peopleFailed: 0 }));
  let cardsReadByBots = 0;
  const started = process.hrtime.bigint();

  for (const q of traffic.requests) {
    const k = who[q.kind];
    const b = buckets[Math.min(buckets.length - 1, Math.floor(q.t / BUCKET))];
    k.sent++;
    const rule = limiter.check(q);
    if (rule) {
      k.blocked++;
      k.byRule[rule]++;
      if (q.kind === 'bot') b.botBlocked++;
      else b.peopleFailed++;
      continue;
    }
    const now = q.t * 1000;
    const slot = free.indexOf(Math.min(...free));
    const wait = Math.max(0, free[slot] - now);
    const known = traffic.cards.has(q.card);
    if (wait > BALANCE_SYSTEM.giveUpMs) {
      k.noAnswer++;
      if (q.kind === 'bot') b.botPassed++;
      else b.peopleFailed++;
      continue;
    }
    free[slot] = now + wait + BALANCE_SYSTEM.serviceMs;
    limiter.answered(q, known);
    k.answered++;
    k.ms.push(Math.round(wait + BALANCE_SYSTEM.serviceMs));
    if (q.kind === 'bot') {
      b.botPassed++;
      if (known) cardsReadByBots++;
    } else b.peopleAnswered++;
  }

  const rulesMs = Number(process.hrtime.bigint() - started) / 1e6;
  const people = [...who.shopper.ms, ...who.store.ms].sort((a, b) => a - b);
  for (const k of Object.values(who)) delete k.ms;
  return {
    rules,
    requests: traffic.requests.length,
    addresses: new Set(traffic.requests.filter((q) => q.kind === 'bot').map((q) => q.ip)).size,
    bot: who.bot,
    shopper: who.shopper,
    store: who.store,
    cardsReadByBots,
    p50Ms: percentile(people, 0.5),
    p95Ms: percentile(people, 0.95),
    buckets,
    rulesMs: Math.round(rulesMs * 10) / 10,
  };
}

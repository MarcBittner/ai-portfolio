import { Authorizer, DEADLINE_MS, REASONS, matchNormalised, type AuthRequest, type Card, type Matcher, type Reason } from "./engine.ts";

function random(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const MERCHANTS: Record<string, string[]> = {
  streambox: ["Streambox", "STREAMBOX.COM 866-555", "Streambox *Monthly"],
  ironworks: ["Ironworks Gym", "IRONWORKS*MEMBERSHIP"],
  cartly: ["Cartly", "CARTLY MKTPLACE 7Q2", "Cartly.com"],
};

export function traffic(count = 1000, seed = 7) {
  const rnd = random(seed);
  const pick = <T>(list: T[]) => list[Math.floor(rnd() * list.length)];
  const names = Object.keys(MERCHANTS);
  const cards: Card[] = Array.from({ length: 200 }, (_, i) => ({
    id: `card-${i}`,
    label: `Card ${i}`,
    state: i % 25 === 0 ? "paused" : "open",
    lockedTo: pick(names),
    perChargeCents: 8000,
    monthlyCents: 20000,
    spentCents: 0,
  }));
  const requests: (AuthRequest & { riskMs: number })[] = [];
  for (let i = 0; i < count; i++) {
    const prior = requests.at(-1);
    if (prior && rnd() < 0.03) {
      requests.push({ ...prior });
      continue;
    }
    const card = pick(cards);
    const merchant = rnd() < 0.04 ? "Gadget Barn" : pick(MERCHANTS[card.lockedTo!]);
    const amountCents = rnd() < 0.03 ? 9500 : 500 + Math.floor(rnd() * 3500);
    const roll = rnd();
    const riskMs = roll < 0.02 ? 400 + Math.floor(rnd() * 800) : roll < 0.1 ? 60 + Math.floor(rnd() * 120) : 8 + Math.floor(rnd() * 30);
    requests.push({ key: `txn-${i}`, cardId: card.id, merchant, amountCents, riskMs });
  }
  return { cards, requests };
}

async function replay(safe: boolean, match: Matcher) {
  const { cards, requests } = traffic();
  const auth = new Authorizer(cards, { safe, match });
  const decisions = [];
  // A retry is sent while the original may still be in flight, so requests go in pairs.
  for (let i = 0; i < requests.length; i += 2)
    decisions.push(...(await Promise.all(requests.slice(i, i + 2).map(({ riskMs, ...r }) => auth.authorize(r, riskMs)))));
  return { auth, decisions };
}

export async function reliability(safe: boolean) {
  const { auth, decisions } = await replay(safe, matchNormalised);
  const times = decisions.map((d) => d.ms).sort((a, b) => a - b);
  const pct = (p: number) => times[Math.min(times.length - 1, Math.floor((p / 100) * times.length))];
  const counts = new Map<Reason, number>();
  for (const d of decisions) if (!d.approved) counts.set(d.reason, (counts.get(d.reason) ?? 0) + 1);
  const audit = auth.audit();
  const late = times.filter((t) => t > DEADLINE_MS).length;
  const targets = [
    { name: "Double charges", target: "0", value: String(audit.doubleCharges), met: audit.doubleCharges === 0 },
    { name: "Charged over a card limit", target: "$0.00", value: "$" + (audit.overLimitCents / 100).toFixed(2), met: audit.overLimitCents === 0 },
    { name: `Answered within ${DEADLINE_MS} ms`, target: "99.9%", value: (100 - (100 * late) / times.length).toFixed(1) + "%", met: late / times.length <= 0.001 },
    { name: "Slowest 1% of answers", target: `under ${DEADLINE_MS} ms`, value: `${pct(99)} ms`, met: pct(99) <= DEADLINE_MS },
  ];
  return {
    requests: decisions.length,
    approved: decisions.filter((d) => d.approved).length,
    p50: pct(50),
    p95: pct(95),
    p99: pct(99),
    targets,
    declines: [...counts].sort((a, b) => b[1] - a[1]).map(([reason, n]) => ({ reason, label: REASONS[reason], n })),
  };
}

export const CHANGES: Record<string, { title: string; summary: string; match: Matcher }> = {
  strict: {
    title: "Tighten merchant lock",
    summary: "Require the merchant descriptor to equal the locked name. It looks safer and passes a happy-path test.",
    match: (lockedTo, merchant) => merchant.toLowerCase() === lockedTo,
  },
  punct: {
    title: "Ignore more punctuation",
    summary: "Also strip asterisks, dots and store numbers before comparing the merchant name.",
    match: (lockedTo, merchant) => merchant.toLowerCase().replace(/[*.]/g, " ").trim().split(/\s+/)[0] === lockedTo,
  },
};

/** Replays the same traffic through the running rule and the proposed one, before anything ships. */
export async function releaseCheck(id: string) {
  const change = CHANGES[id];
  if (!change) return null;
  const before = (await replay(true, matchNormalised)).decisions;
  const after = (await replay(true, change.match)).decisions;
  const newlyDeclined = before.flatMap((b, i) => (b.approved && !after[i].approved ? [after[i]] : []));
  const newlyApproved = before.flatMap((b, i) => (b.reason === "wrong_merchant" && after[i].approved ? [after[i]] : []));
  const approvedBefore = before.filter((d) => d.approved).length;
  const rate = newlyDeclined.length / approvedBefore;
  const ship = rate <= 0.005 && newlyApproved.length === 0;
  return {
    id,
    title: change.title,
    summary: change.summary,
    ship,
    approvedBefore,
    newlyDeclined: newlyDeclined.length,
    newlyApproved: newlyApproved.length,
    examples: [...new Set(newlyDeclined.map((d) => d.merchant))].slice(0, 4),
    why: ship
      ? "No good charge is newly declined and no blocked charge gets through."
      : `${(100 * rate).toFixed(1)}% of charges that work today would be declined (limit 0.5%).`,
  };
}

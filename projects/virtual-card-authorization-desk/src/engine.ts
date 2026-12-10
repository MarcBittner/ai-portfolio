export type Card = {
  id: string;
  label: string;
  state: "open" | "paused" | "closed";
  lockedTo: string | null;
  perChargeCents: number;
  monthlyCents: number;
  spentCents: number;
};

export type AuthRequest = { key: string; cardId: string; merchant: string; amountCents: number };

export const REASONS = {
  approved: "Approved",
  approved_stand_in: "Approved on card rules alone (risk check too slow)",
  unknown_card: "No such card",
  invalid_amount: "Amount is not valid",
  card_paused: "Card is paused",
  card_closed: "Card is closed",
  wrong_merchant: "Card is locked to another merchant",
  over_charge_limit: "Over the per-charge limit",
  over_monthly_limit: "Over the monthly limit",
  key_reused: "Request id reused for a different charge",
  risk_slow: "Risk check too slow for an amount this large",
  network_timeout: "No answer before the network deadline",
} as const;
export type Reason = keyof typeof REASONS;

export type Decision = AuthRequest & { approved: boolean; reason: Reason; replay: boolean; ms: number };

export const DEADLINE_MS = 250;
export const STAND_IN_CENTS = 5000;

export type Matcher = (lockedTo: string, merchant: string) => boolean;

/** Card networks send one merchant under many descriptors: "STREAMBOX.COM 866-555", "Streambox *Monthly". */
export const matchNormalised: Matcher = (lockedTo, merchant) => merchant.toLowerCase().split(/[^a-z0-9]+/)[0] === lockedTo;

const yieldToOthers = () => new Promise<void>((resolve) => setImmediate(resolve));

export class Authorizer {
  cards: Map<string, Card>;
  seen = new Map<string, Decision>();
  charges: Decision[] = [];
  private queues = new Map<string, Promise<unknown>>();
  safe: boolean;
  match: Matcher;

  constructor(cards: Card[], opts: { safe?: boolean; match?: Matcher } = {}) {
    this.cards = new Map(cards.map((c) => [c.id, { ...c }]));
    this.safe = opts.safe ?? true;
    this.match = opts.match ?? matchNormalised;
  }

  authorize(req: AuthRequest, riskMs = 12): Promise<Decision> {
    if (!this.safe) return this.decide(req, riskMs);
    // One decision at a time per card. In a document database this is a unique index on the key
    // plus one conditional update on the card.
    const next = (this.queues.get(req.cardId) ?? Promise.resolve()).then(() => this.decide(req, riskMs));
    this.queues.set(req.cardId, next.catch(() => {}));
    return next;
  }

  private async decide(req: AuthRequest, riskMs: number): Promise<Decision> {
    const done = (reason: Reason, ms: number): Decision => ({
      ...req,
      reason,
      approved: reason === "approved" || reason === "approved_stand_in",
      replay: false,
      ms,
    });
    if (this.safe) {
      const first = this.seen.get(req.key);
      if (first) {
        const same = first.cardId === req.cardId && first.merchant === req.merchant && first.amountCents === req.amountCents;
        return same ? { ...first, replay: true, ms: 3 } : done("key_reused", 3);
      }
    }
    const card = this.cards.get(req.cardId);
    const spent = card?.spentCents ?? 0;
    await yieldToOthers();

    let reason = this.rules(card, req, spent);
    let ms = 6;
    if (reason === "approved") {
      if (ms + riskMs <= DEADLINE_MS) ms += riskMs;
      else if (this.safe) {
        reason = req.amountCents <= STAND_IN_CENTS ? "approved_stand_in" : "risk_slow";
        ms = DEADLINE_MS - 40;
      } else {
        reason = "network_timeout";
        ms += riskMs;
      }
    }
    const decision = done(reason, ms);
    if (card && decision.approved) {
      card.spentCents = spent + req.amountCents;
      this.charges.push(decision);
    }
    if (this.safe) this.seen.set(req.key, decision);
    return decision;
  }

  private rules(card: Card | undefined, req: AuthRequest, spent: number): Reason {
    if (!card) return "unknown_card";
    if (!Number.isSafeInteger(req.amountCents) || req.amountCents <= 0) return "invalid_amount";
    if (card.state === "paused") return "card_paused";
    if (card.state === "closed") return "card_closed";
    if (card.lockedTo && !this.match(card.lockedTo, req.merchant)) return "wrong_merchant";
    if (req.amountCents > card.perChargeCents) return "over_charge_limit";
    if (spent + req.amountCents > card.monthlyCents) return "over_monthly_limit";
    return "approved";
  }

  /** What the cardholder was really charged, and what went wrong with it. */
  audit() {
    const byKey = new Map<string, number>();
    const byCard = new Map<string, number>();
    let doubleCharges = 0;
    for (const c of this.charges) {
      const n = byKey.get(c.key) ?? 0;
      if (n > 0) doubleCharges++;
      byKey.set(c.key, n + 1);
      byCard.set(c.cardId, (byCard.get(c.cardId) ?? 0) + c.amountCents);
    }
    let overLimitCents = 0;
    for (const [id, total] of byCard) overLimitCents += Math.max(0, total - this.cards.get(id)!.monthlyCents);
    return { chargedCents: this.charges.reduce((a, c) => a + c.amountCents, 0), doubleCharges, overLimitCents };
  }
}

export const dollars = (cents: number) => "$" + (cents / 100).toFixed(2);

export const CARDS: Card[] = [
  { id: "streaming", label: "Streaming card, locked to Streambox", state: "open", lockedTo: "streambox", perChargeCents: 2500, monthlyCents: 6000, spentCents: 0 },
  { id: "shopping", label: "Shopping card, $200 a month", state: "open", lockedTo: null, perChargeCents: 15000, monthlyCents: 20000, spentCents: 0 },
  { id: "gym", label: "Gym card, paused by the cardholder", state: "paused", lockedTo: "ironworks", perChargeCents: 6000, monthlyCents: 6000, spentCents: 0 },
];

export type Sale = {
  type: "sale";
  eventId: string;
  orderId: string;
  campaign: string;
  amountCents: number;
  code: string | null;
  clickedCreator: string | null;
  clickAgeDays: number | null;
};
export type Refund = { type: "refund"; eventId: string; orderId: string };
export type ShopEvent = Sale | Refund;

export type Result<T> = { ok: true; value: T } | { ok: false; error: string };

export type Facts = {
  codeOwner: string | null;
  rateBps: ReadonlyMap<string, number>;
  credit: { creator: string; commissionCents: number } | null;
  saleSeen: boolean;
};

export type Decision =
  | { kind: "credit"; creator: string; commissionCents: number; why: string }
  | { kind: "reverse"; creator: string; commissionCents: number; why: string }
  | { kind: "nothing"; why: string }
  | { kind: "retry"; why: string };

export const LINK_WINDOW_DAYS = 7;

const text = (v: unknown): string | null => (typeof v === "string" && v.length > 0 && v.length <= 80 ? v : null);

export function parseEvent(input: unknown): Result<ShopEvent> {
  if (typeof input !== "object" || input === null) return { ok: false, error: "the event is not an object" };
  const e = input as Record<string, unknown>;
  const eventId = text(e.eventId);
  const orderId = text(e.orderId);
  if (!eventId || !orderId) return { ok: false, error: "eventId and orderId are required" };
  if (e.type === "refund") return { ok: true, value: { type: "refund", eventId, orderId } };
  if (e.type !== "sale") return { ok: false, error: "type must be sale or refund" };
  const campaign = text(e.campaign);
  if (!campaign) return { ok: false, error: "campaign is required" };
  const amount = e.amountCents;
  if (typeof amount !== "number" || !Number.isInteger(amount) || amount <= 0 || amount > 100_000_000)
    return { ok: false, error: `amountCents must be a whole number of cents, got ${JSON.stringify(amount) ?? "nothing"}` };
  const age = typeof e.clickAgeDays === "number" && e.clickAgeDays >= 0 ? e.clickAgeDays : null;
  return {
    ok: true,
    value: {
      type: "sale",
      eventId,
      orderId,
      campaign,
      amountCents: amount,
      code: text(e.code),
      clickedCreator: text(e.clickedCreator),
      clickAgeDays: age,
    },
  };
}

export const commission = (amountCents: number, rateBps: number): number => Math.round((amountCents * rateBps) / 10_000);

const dollars = (c: number): string => `$${(c / 100).toFixed(2)}`;

export function decide(event: ShopEvent, facts: Facts): Decision {
  if (event.type === "refund") {
    if (!facts.saleSeen) return { kind: "retry", why: "the refund arrived before its sale" };
    if (!facts.credit) return { kind: "nothing", why: "refunded order had no creator, nothing to take back" };
    const { creator, commissionCents } = facts.credit;
    return { kind: "reverse", creator, commissionCents: -commissionCents, why: `refund takes back ${dollars(commissionCents)}` };
  }
  const linked =
    event.clickedCreator && event.clickAgeDays !== null && event.clickAgeDays <= LINK_WINDOW_DAYS ? event.clickedCreator : null;
  const creator = facts.codeOwner ?? linked;
  if (!creator) {
    const why = event.clickedCreator
      ? `the link click was ${event.clickAgeDays} days old, past the ${LINK_WINDOW_DAYS} day window`
      : "no creator code and no creator link";
    return { kind: "nothing", why };
  }
  const via = facts.codeOwner ? `code ${event.code}` : `link click ${event.clickAgeDays} days earlier`;
  const rate = facts.rateBps.get(creator);
  if (rate === undefined) return { kind: "retry", why: `${creator} has no commission rate for ${event.campaign}` };
  const cents = commission(event.amountCents, rate);
  return {
    kind: "credit",
    creator,
    commissionCents: cents,
    why: `${via}: ${rate / 100}% of ${dollars(event.amountCents)} is ${dollars(cents)}`,
  };
}

import { CAMPAIGNS, CREATORS, MISSING } from "./db.ts";

// Invented orders. The same batch number always gives the same events.
export function salesBatch(batch: number): Record<string, unknown>[] {
  const sale = (n: number, extra: Record<string, unknown>) => ({
    type: "sale",
    eventId: `evt-${batch}-${n}`,
    orderId: `ORD-${batch}${String(n).padStart(3, "0")}`,
    campaign: CAMPAIGNS[n % 2],
    amountCents: 1800 + ((n * 737 + batch * 211) % 90) * 100 + 99,
    ...extra,
  });
  const out: Record<string, unknown>[] = [];
  for (let n = 1; n <= 30; n++) {
    const who = CREATORS[n % CREATORS.length]!;
    if (n <= 18) out.push(sale(n, { code: who.code }));
    else if (n <= 24) out.push(sale(n, { clickedCreator: who.creator, clickAgeDays: n % 5 }));
    else if (n === 25) out.push(sale(n, { clickedCreator: who.creator, clickAgeDays: 19 }));
    else if (n <= 27) out.push(sale(n, {}));
    else out.push(sale(n, { campaign: MISSING.campaign, code: "KETTLE" }));
  }
  const refund = (n: number, order: number) => ({
    type: "refund",
    eventId: `evt-${batch}-r${n}`,
    orderId: `ORD-${batch}${String(order).padStart(3, "0")}`,
  });
  out.unshift(refund(1, 3));
  out.push(refund(2, 7), refund(3, 12));
  out.push(out[2]!, out[5]!, out[9]!, out[14]!);
  out.push(sale(31, { code: "MAPLE10", amountCents: "49.00" }));
  return out;
}

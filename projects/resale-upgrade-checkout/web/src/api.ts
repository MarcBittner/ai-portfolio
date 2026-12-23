export type Listing = { id: string; source: string; seatKey: string; zone: string; priceCents: number; ageSeconds: number };
export type Step = { at: string; text: string; outcome: string };
export type Order = { id: string; kind: string; seatKey: string; source: string; chargeCents: number; status: string; message: string; steps: Step[] };
export type Offer = { seatKey: string; zone: string; currentValueCents: number; creditCents: number; upgradeCents: number; demandFactor: number; timeFactor: number };
export type State = {
  listings: Listing[];
  rejected: { source: string; raw: string; reason: string }[];
  ticket: { seatKey: string; zone: string; paidCents: number };
  offers: Offer[];
  orders: Order[];
  ledger: { orderId: string; action: string; cents: number }[];
  checks: { seatsSoldTwice: number; capturedWithoutSeatCents: number; openHolds: number; awaitingReconcile: number };
};
export type Result = { order: Order; replayed: boolean; newPriceCents?: number };
export type Rush = { buyers: number; seats: number; ticketsIssued: number; seatsSoldTwice: number; declined: number; tooLate: number; doubleClicksAbsorbed: number; milliseconds: number };

const random = () => Math.random().toString(36).slice(2) + Date.now().toString(36);

export const newKey = random;

function visitor(): string {
  let id = sessionStorage.getItem("visitor");
  if (!id) sessionStorage.setItem("visitor", (id = random()));
  return id;
}

export async function call<T>(path: string, body?: unknown, method = body ? "POST" : "GET"): Promise<T> {
  const res = await fetch(path, {
    method,
    headers: { "X-Visitor": visitor(), ...(body ? { "Content-Type": "application/json" } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) throw new Error(`${path} answered ${res.status}`);
  return (res.status === 204 ? undefined : await res.json()) as T;
}

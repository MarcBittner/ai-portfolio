// A deliberately flawed payments API, in memory. Every handler named *Current or *QuickFix is vulnerable on purpose.
import { createHmac, timingSafeEqual } from "node:crypto";

export type Build = "current" | "quickfix" | "fixed";

export interface Req {
  user?: string;
  ip?: string;
  body?: Record<string, unknown>;
  headers?: Record<string, string>;
  query?: Record<string, string>;
}
export interface Res { status: number; body: unknown }

export const WEBHOOK_SECRET = "demo-webhook-secret";
export const TEST_KEY = "sk_test_demo_0000";
const LIVE_KEY = "sk_live_demo_only";

export function newWorld() {
  return {
    balances: { alice: 10_000, bob: 2_000, mallory: 1_000 } as Record<string, number>,
    cards: [
      { id: "card_1001", owner: "alice", last4: "4242", limit: 500_000 },
      { id: "card_1002", owner: "bob", last4: "1881", limit: 250_000 },
      { id: "card_1003", owner: "mallory", last4: "0005", limit: 50_000 },
    ],
    otp: { alice: "000137" } as Record<string, string>,
    attemptsByIp: {} as Record<string, number>,
    attemptsByAccount: {} as Record<string, number>,
    inFlight: new Set<string>(),
  };
}
export type World = ReturnType<typeof newWorld>;

const ok = (body: unknown): Res => ({ status: 200, body });
const fail = (status: number, error: string): Res => ({ status, body: { error } });
const dbRoundTrip = () => new Promise<void>((r) => setImmediate(r));

export async function transferCurrent(w: World, req: Req): Promise<Res> {
  const from = req.user!;
  const { to, amount } = req.body as { to: string; amount: number };
  if (amount > w.balances[from]!) return fail(402, "insufficient funds");
  await dbRoundTrip();
  w.balances[from]! -= amount;
  w.balances[to]! += amount;
  return ok({ sent: amount });
}

export async function transferQuickFix(w: World, req: Req): Promise<Res> {
  const key = req.headers?.["idempotency-key"] ?? "";
  if (w.inFlight.has(key)) return fail(409, "duplicate request");
  w.inFlight.add(key);
  try {
    return await transferCurrent(w, req);
  } finally {
    w.inFlight.delete(key);
  }
}

export async function transferFixed(w: World, req: Req): Promise<Res> {
  const from = req.user!;
  const { to, amount } = req.body as { to: string; amount: number };
  if (!Number.isSafeInteger(amount) || amount <= 0) return fail(400, "amount must be a positive integer");
  if (!(to in w.balances) || to === from) return fail(400, "unknown recipient");
  await dbRoundTrip();
  // Check and debit with no await between them: in SQL, UPDATE ... WHERE balance >= amount.
  if (amount > w.balances[from]!) return fail(402, "insufficient funds");
  w.balances[from]! -= amount;
  w.balances[to]! += amount;
  return ok({ sent: amount });
}

export function getCardCurrent(w: World, req: Req): Res {
  const card = w.cards.find((c) => c.id === req.query?.id);
  return card ? ok(card) : fail(404, "not found");
}

export function getCardFixed(w: World, req: Req): Res {
  const card = w.cards.find((c) => c.id === req.query?.id && c.owner === req.user);
  return card ? ok(card) : fail(404, "not found");
}

function checkCode(w: World, account: string, code: string): Res {
  return w.otp[account] === code ? ok({ session: `session-for-${account}` }) : fail(401, "wrong code");
}

export function otpCurrent(w: World, req: Req): Res {
  const { account, code } = req.body as { account: string; code: string };
  return checkCode(w, account, code);
}

export function otpQuickFix(w: World, req: Req): Res {
  const ip = req.ip ?? "";
  w.attemptsByIp[ip] = (w.attemptsByIp[ip] ?? 0) + 1;
  if (w.attemptsByIp[ip] > 10) return fail(429, "too many requests from this address");
  return otpCurrent(w, req);
}

export function otpFixed(w: World, req: Req): Res {
  const { account, code } = req.body as { account: string; code: string };
  w.attemptsByAccount[account] = (w.attemptsByAccount[account] ?? 0) + 1;
  if (w.attemptsByAccount[account] > 5) return fail(429, "account locked, request a new code");
  return checkCode(w, account, code);
}

export function sign(raw: string): string {
  return createHmac("sha256", WEBHOOK_SECRET).update(raw).digest("hex");
}

function credit(w: World, raw: string): Res {
  const event = JSON.parse(raw) as { account: string; amount: number };
  w.balances[event.account]! += event.amount;
  return ok({ credited: event.amount });
}

export function webhookCurrent(w: World, req: Req): Res {
  const raw = String(req.body?.raw);
  const sig = req.headers?.["x-signature"];
  if (sig && sig !== sign(raw)) return fail(401, "bad signature");
  return credit(w, raw);
}

export function webhookFixed(w: World, req: Req): Res {
  const raw = String(req.body?.raw);
  const given = Buffer.from(req.headers?.["x-signature"] ?? "");
  const want = Buffer.from(sign(raw));
  if (given.length !== want.length || !timingSafeEqual(given, want)) return fail(401, "bad signature");
  return credit(w, raw);
}

export function searchCards(w: World, req: Req): Res {
  const term = req.query?.q ?? "";
  // The user's text is only ever compared as a value; it never becomes part of a query.
  return ok(w.cards.filter((c) => c.owner === req.user && c.last4.includes(term)));
}

const RECEIPT_HOSTS = new Set(["receipts.example.com"]);

export function fetchReceipt(_w: World, req: Req): Res {
  let url: URL;
  try {
    url = new URL(String(req.body?.url));
  } catch {
    return fail(400, "not a URL");
  }
  if (url.protocol !== "https:" || !RECEIPT_HOSTS.has(url.hostname)) return fail(400, "host not allowed");
  return ok({ wouldFetch: url.href });
}

export function adminBalances(w: World, req: Req): Res {
  if (req.headers?.authorization !== `Bearer ${LIVE_KEY}`) return fail(401, "unauthorized");
  return ok(w.balances);
}

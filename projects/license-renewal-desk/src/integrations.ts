import type { Db } from "./db.js";

export type FinanceMode = "healthy" | "reply_lost" | "down";
export type Handler = "before" | "after";

export const TIMEOUT_MS = 500;
export const ATTEMPTS = 3;

async function record(db: Db, renewalId: number, system: string, attempt: number, outcome: string) {
  await db.query("INSERT INTO integration_calls (renewal_id, system, attempt, outcome) VALUES ($1,$2,$3,$4)", [
    renewalId, system, attempt, outcome,
  ]);
}

export async function lookupLicense(db: Db, base: string, renewalId: number, licenseNo: string) {
  const res = await fetch(`${base}/sim/board/licenses/${encodeURIComponent(licenseNo)}`, {
    signal: AbortSignal.timeout(TIMEOUT_MS * 4),
  });
  await record(db, renewalId, "Licensing board", 1, `answered ${res.status}`);
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`Licensing board answered ${res.status}`);
  return (await res.json()) as { holder: string; standing: string };
}

export async function chargeFee(
  db: Db, base: string, renewal: { id: number; fee_cents: number }, mode: FinanceMode, handler: Handler,
): Promise<boolean> {
  for (let attempt = 1; attempt <= ATTEMPTS; attempt++) {
    const headers: Record<string, string> = {
      "content-type": "application/json", "x-sim-mode": mode, "x-attempt": String(attempt),
    };
    // The fix: every retry of one renewal carries the same key, so finance stores one charge.
    if (handler === "after") headers["idempotency-key"] = `renewal-${renewal.id}`;
    try {
      const res = await fetch(`${base}/sim/finance/charges`, {
        method: "POST",
        headers,
        body: JSON.stringify({ renewalId: renewal.id, amountCents: renewal.fee_cents }),
        signal: AbortSignal.timeout(TIMEOUT_MS),
      });
      const body = (await res.json()) as { duplicate?: boolean };
      await record(db, renewal.id, "Finance", attempt,
        res.ok ? (body.duplicate ? "answered: already charged, nothing added" : "answered: charged") : `answered ${res.status}`);
      if (res.ok) return true;
    } catch {
      await record(db, renewal.id, "Finance", attempt, `no reply within ${TIMEOUT_MS} ms`);
    }
  }
  return false;
}

import type { Provider } from "./types";

export type ChargeResult = { ok: true } | { ok: false; unknown: boolean; error: string };

export interface Charge {
  provider: Provider;
  key: string;
  cents: number;
}

/** Stand-in for two card processors. Each one honours an idempotency key on its own: neither knows what the other has charged. */
export class Gateway {
  readonly charges = new Map<string, Charge>();
  degraded: Provider | null = null;

  charge(provider: Provider, key: string, cents: number): ChargeResult {
    if (!Number.isInteger(cents)) return { ok: false, unknown: false, error: "amount_not_whole_cents" };
    if (this.find(provider, key)) return { ok: true };
    if (this.degraded === provider) {
      // Every other timed-out request still took the money: the dangerous case.
      if (Number(key.slice(-1)) % 2 === 0) this.charges.set(`${provider}|${key}`, { provider, key, cents });
      return { ok: false, unknown: true, error: "gateway_timeout" };
    }
    this.charges.set(`${provider}|${key}`, { provider, key, cents });
    return { ok: true };
  }

  /** Looks a charge up by key at the provider that was asked. */
  find(provider: Provider, key: string): Charge | undefined {
    return this.charges.get(`${provider}|${key}`);
  }

  doubleCharged(): number {
    const keys = [...this.charges.values()].map((c) => c.key);
    return keys.length - new Set(keys).size;
  }
}

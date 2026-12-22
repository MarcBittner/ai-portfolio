export interface Institution {
  id: string;
  name: string;
  share: number;
}

export const INSTITUTIONS: Institution[] = [
  { id: "bluefin", name: "Bluefin Card Bank", share: 0.34 },
  { id: "harbor", name: "Harbor Student Loans", share: 0.2 },
  { id: "pinecrest", name: "Pinecrest Credit Union", share: 0.18 },
  { id: "summit", name: "Summit Auto Finance", share: 0.16 },
  { id: "juniper", name: "Juniper Mortgage", share: 0.12 },
];

export const FAILING_ID = "harbor";
export const TIMEOUT_MS = 2000;

export type Random = () => number;

export function seeded(seed: number): Random {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export interface UpstreamResult {
  outcome: "ok" | "timeout";
  durationMs: number;
  /** A timed-out debit may still have gone through: the reply was lost, not the request. */
  debited: boolean;
}

export class SimulatedInstitutions {
  private random: Random;
  private debits = new Map<string, number>();
  private seenKeys = new Set<string>();
  outage = false;

  constructor(random: Random) {
    this.random = random;
  }

  call(institution: string, write: { paymentId: string; key?: string } | null): UpstreamResult {
    const slow = this.outage && institution === FAILING_ID && this.random() < 0.8;
    const durationMs = slow ? TIMEOUT_MS : Math.round(70 + this.random() * 180);
    let debited = false;
    if (write) {
      const repeat = write.key !== undefined && this.seenKeys.has(write.key);
      debited = !repeat && (!slow || this.random() < 0.7);
      if (debited) {
        this.debits.set(write.paymentId, (this.debits.get(write.paymentId) ?? 0) + 1);
        if (write.key !== undefined) this.seenKeys.add(write.key);
      }
    }
    return { outcome: slow ? "timeout" : "ok", durationMs, debited };
  }

  debitCount(paymentId: string): number {
    return this.debits.get(paymentId) ?? 0;
  }
}

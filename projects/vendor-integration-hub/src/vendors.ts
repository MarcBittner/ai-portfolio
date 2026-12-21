import { hash, mulberry32 } from "./rng.ts";
import { PermanentError, RetryableError, type Kind, type Subject, type Verification } from "./types.ts";

export type Mode = "ok" | "flaky" | "down";

export interface VendorState {
  id: string;
  kind: Kind;
  mode: Mode;
  failRate: number;
  calls: number;
  failures: number;
}

type Raw = Record<string, unknown>;

interface VendorDef {
  id: string;
  kind: Kind;
  transport: (s: Subject, h: number) => Raw;
  adapt: (raw: Raw, s: Subject) => Omit<Verification, "kind" | "vendor">;
}

const UNKNOWN_COUNTRY = "ZZ";

export const WATCHLIST = ["viktor petrov", "kestrel imports"];

const DEFS: VendorDef[] = [
  {
    id: "registry-lookup",
    kind: "kyb",
    transport: (s, h) => ({
      ref: `reg_${h.toString(16)}`,
      company_status: /holdings|dissolved/i.test(s.name) ? "DISSOLVED" : s.type === "person" ? "NOT_FOUND" : "ACTIVE",
      ubo_count: 1 + (h % 3),
    }),
    adapt: (r) => {
      const active = r.company_status === "ACTIVE";
      return {
        decision: active ? "pass" : r.company_status === "NOT_FOUND" ? "review" : "fail",
        score: active ? 8 : r.company_status === "NOT_FOUND" ? 45 : 90,
        reasons: active ? [] : [`registry status ${String(r.company_status).toLowerCase()}`],
        evidence: [{ field: "company_status", value: String(r.company_status) }, { field: "ubo_count", value: String(r.ubo_count) }],
        vendorRef: String(r.ref),
      };
    },
  },
  {
    id: "idv-scan",
    kind: "kyc",
    transport: (s, h) => ({ ref: `idv_${h.toString(16)}`, doc_valid: !/forged/i.test(s.name), face_match: 0.82 + (h % 17) / 100 }),
    adapt: (r) => {
      const ok = r.doc_valid === true && Number(r.face_match) >= 0.8;
      return {
        decision: ok ? "pass" : "fail",
        score: ok ? Math.round((1 - Number(r.face_match)) * 100) : 85,
        reasons: ok ? [] : ["document or face match failed"],
        evidence: [{ field: "face_match", value: Number(r.face_match).toFixed(2) }, { field: "doc_valid", value: String(r.doc_valid) }],
        vendorRef: String(r.ref),
      };
    },
  },
  {
    id: "sanctions-screen",
    kind: "aml",
    transport: (s, h) => ({
      ref: `aml_${h.toString(16)}`,
      hits: WATCHLIST.includes(s.name.toLowerCase()) ? [{ list: "PEP-watchlist", name_score: 0.93 }] : [],
    }),
    adapt: (r) => {
      const hits = r.hits as { list: string; name_score: number }[];
      return {
        decision: hits.length ? "review" : "pass",
        score: hits.length ? 72 : 3,
        reasons: hits.map((x) => `possible match on ${x.list} (${x.name_score})`),
        evidence: [{ field: "hits", value: String(hits.length) }],
        vendorRef: String(r.ref),
      };
    },
  },
  {
    id: "device-risk",
    kind: "fraud",
    transport: (s, h) => ({ ref: `frd_${h.toString(16)}`, risk: /kestrel/i.test(s.name) ? 910 : h % 220, signals: /kestrel/i.test(s.name) ? ["emulator", "velocity"] : [] }),
    adapt: (r) => {
      const score = Math.min(100, Math.round(Number(r.risk) / 10));
      const signals = r.signals as string[];
      return {
        decision: score >= 70 ? "fail" : score >= 40 ? "review" : "pass",
        score,
        reasons: signals.map((x) => `signal: ${x}`),
        evidence: [{ field: "risk_raw", value: String(r.risk) }],
        vendorRef: String(r.ref),
      };
    },
  },
  {
    id: "open-banking",
    kind: "bank",
    transport: (_s, h) => ({ ref: `bnk_${h.toString(16)}`, account_age_days: 200 + (h % 900), nsf_30d: h % 9 === 0 ? 3 : 0 }),
    adapt: (r) => {
      const nsf = Number(r.nsf_30d);
      return {
        decision: nsf >= 3 ? "review" : "pass",
        score: nsf >= 3 ? 55 : 10,
        reasons: nsf >= 3 ? [`${nsf} returned payments in 30 days`] : [],
        evidence: [{ field: "account_age_days", value: String(r.account_age_days) }, { field: "nsf_30d", value: String(nsf) }],
        vendorRef: String(r.ref),
      };
    },
  },
];

export class VendorFleet {
  readonly state = new Map<string, VendorState>();
  private readonly defs = new Map<string, VendorDef>();
  private readonly rand: () => number;

  private readonly latencyMs: number;
  private readonly sleep: (ms: number) => Promise<void>;

  constructor(latencyMs = 25, seed = 7, sleep: (ms: number) => Promise<void> = (ms) => new Promise((r) => setTimeout(r, ms))) {
    this.latencyMs = latencyMs;
    this.sleep = sleep;
    this.rand = mulberry32(seed);
    for (const d of DEFS) {
      this.defs.set(d.kind, d);
      this.state.set(d.id, { id: d.id, kind: d.kind, mode: "ok", failRate: 0, calls: 0, failures: 0 });
    }
  }

  vendorFor(kind: Kind): string {
    return this.defs.get(kind)!.id;
  }

  setMode(id: string, mode: Mode, failRate = 0.6): VendorState {
    const st = this.state.get(id);
    if (!st) throw new PermanentError(`unknown vendor ${id}`, 404);
    st.mode = mode;
    st.failRate = mode === "flaky" ? failRate : mode === "down" ? 1 : 0;
    return st;
  }

  async call(kind: Kind, subject: Subject): Promise<Verification> {
    const def = this.defs.get(kind)!;
    const st = this.state.get(def.id)!;
    st.calls++;
    await this.sleep(this.latencyMs);
    if (subject.country === UNKNOWN_COUNTRY) {
      st.failures++;
      throw new PermanentError(`${def.id}: 422 unsupported jurisdiction ${UNKNOWN_COUNTRY}`);
    }
    if (st.failRate > 0 && this.rand() < st.failRate) {
      st.failures++;
      const roll = this.rand();
      throw new RetryableError(`${def.id}: ${roll < 0.4 ? "429 rate limited" : roll < 0.8 ? "503 unavailable" : "timeout"}`, roll < 0.4 ? 429 : 503);
    }
    const raw = def.transport(subject, hash(`${subject.name}|${def.id}`));
    return { kind, vendor: def.id, ...def.adapt(raw, subject) };
  }
}

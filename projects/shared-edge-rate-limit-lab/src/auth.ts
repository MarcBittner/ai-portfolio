import { createHmac, timingSafeEqual } from "node:crypto";

export type Scope = "read" | "write" | "admin";
export interface Principal {
  tenant: string;
  scopes: Scope[];
}

const SECRET = "demo-signing-secret-not-for-production";
const revoked = new Set<string>(["k_revoked01"]);

export function sign(id: string): string {
  return createHmac("sha256", SECRET).update(id).digest("hex").slice(0, 16);
}

const REGISTRY: Record<string, Principal> = {
  k_free0001: { tenant: "acme-free", scopes: ["read"] },
  k_pro00001: { tenant: "globex-pro", scopes: ["read", "write"] },
  k_revoked01: { tenant: "initech", scopes: ["read", "write"] },
};

export function demoKeys(): { label: string; key: string }[] {
  return [
    { label: "free tenant, read only", key: `k_free0001.${sign("k_free0001")}` },
    { label: "pro tenant, read and write", key: `k_pro00001.${sign("k_pro00001")}` },
    { label: "revoked key", key: `k_revoked01.${sign("k_revoked01")}` },
    { label: "tampered signature", key: "k_pro00001.0000000000000000" },
  ];
}

export type AuthResult = { ok: true; principal: Principal } | { ok: false; status: 401 | 403; why: string };

export function authenticate(header: string | undefined, need: Scope): AuthResult {
  if (!header) return { ok: false, status: 401, why: "no key supplied" };
  const [id, sig = ""] = header.split(".");
  const want = Buffer.from(sign(id));
  const got = Buffer.from(sig.padEnd(want.length, "x").slice(0, want.length));
  if (!timingSafeEqual(want, got) || sig.length !== want.length) return { ok: false, status: 401, why: "signature does not match" };
  if (revoked.has(id)) return { ok: false, status: 401, why: "key revoked" };
  const p = REGISTRY[id];
  if (!p) return { ok: false, status: 401, why: "unknown key" };
  if (!p.scopes.includes(need)) return { ok: false, status: 403, why: `key lacks the ${need} scope` };
  return { ok: true, principal: p };
}

export const PLANS: Record<string, { ratePerSec: number; burst: number }> = {
  "acme-free": { ratePerSec: 5, burst: 10 },
  "globex-pro": { ratePerSec: 50, burst: 100 },
};

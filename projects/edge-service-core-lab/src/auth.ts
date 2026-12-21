import { createHash, createHmac, timingSafeEqual } from "node:crypto";

export interface Principal {
  tenant: string;
  keyId: string;
  plan: "free" | "pro";
  policy: Statement[];
}
export interface Statement {
  effect: "allow" | "deny";
  actions: string[];
  resources: string[];
}

const sha = (s: string) => createHash("sha256").update(s).digest("hex");

const globMatch = (pattern: string, value: string) =>
  new RegExp("^" + pattern.split("*").map((p) => p.replace(/[.+?^${}()|[\]\\]/g, "\\$&")).join(".*") + "$").test(value);

/** Explicit deny wins; otherwise any matching allow; otherwise default deny. */
export function authorize(policy: Statement[], action: string, resource: string): { allowed: boolean; reason: string } {
  const matches = policy.filter(
    (s) => s.actions.some((a) => globMatch(a, action)) && s.resources.some((r) => globMatch(r, resource)),
  );
  const deny = matches.find((s) => s.effect === "deny");
  if (deny) return { allowed: false, reason: `explicit deny on ${deny.actions.join(",")}` };
  if (matches.some((s) => s.effect === "allow")) return { allowed: true, reason: "matched allow" };
  return { allowed: false, reason: "no statement allows this action (default deny)" };
}

export class KeyRegistry {
  private byHash = new Map<string, Principal>();

  register(rawKey: string, p: Principal) {
    this.byHash.set(sha(rawKey), p);
  }

  lookup(rawKey: string | undefined): Principal | undefined {
    if (!rawKey) return undefined;
    const h = sha(rawKey);
    for (const [k, v] of this.byHash) {
      const a = Buffer.from(k);
      const b = Buffer.from(h);
      if (a.length === b.length && timingSafeEqual(a, b)) return v;
    }
    return undefined;
  }
}

/** Short-lived service token: base64url(payload).hmac. Verifies signature and expiry. */
export function signToken(secret: string, claims: { sub: string; tenant: string; exp: number }): string {
  const body = Buffer.from(JSON.stringify(claims)).toString("base64url");
  return `${body}.${createHmac("sha256", secret).update(body).digest("base64url")}`;
}

export function verifyToken(secret: string, token: string, nowSec: number) {
  const [body, sig] = token.split(".");
  if (!body || !sig) return { ok: false as const, reason: "malformed token" };
  const want = createHmac("sha256", secret).update(body).digest("base64url");
  if (want.length !== sig.length || !timingSafeEqual(Buffer.from(want), Buffer.from(sig)))
    return { ok: false as const, reason: "bad signature" };
  const claims = JSON.parse(Buffer.from(body, "base64url").toString()) as { sub: string; tenant: string; exp: number };
  if (claims.exp <= nowSec) return { ok: false as const, reason: "token expired" };
  return { ok: true as const, claims };
}

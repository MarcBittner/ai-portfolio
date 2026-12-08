import { createHmac, randomBytes, timingSafeEqual } from "node:crypto";
import type { Tenant } from "./legacy";

export type Scope = "member:read" | "plan:write" | "contact:write";
export interface Claims { tenant: Tenant; scopes: Scope[]; exp: number }

// Per-process secrets: the demo is its own authorization server, so nothing is stored.
const SIGNING_KEY = randomBytes(32);
const CLIENTS: Record<string, { secret: string; tenant: Tenant; scopes: Scope[] }> = {
  "agent-harbor": { secret: randomBytes(24).toString("hex"), tenant: "harbor", scopes: ["member:read", "plan:write", "contact:write"] },
  "agent-pinecrest": { secret: randomBytes(24).toString("hex"), tenant: "pinecrest", scopes: ["member:read", "plan:write", "contact:write"] },
};

const sign = (body: string) => createHmac("sha256", SIGNING_KEY).update(body).digest("base64url");

export function clientCredentials(clientId: string, clientSecret: string, ttlSeconds = 300): string {
  const c = CLIENTS[clientId];
  if (!c || c.secret !== clientSecret) throw new Error("invalid_client");
  const claims: Claims = { tenant: c.tenant, scopes: c.scopes, exp: Math.floor(Date.now() / 1000) + ttlSeconds };
  const body = Buffer.from(JSON.stringify(claims)).toString("base64url");
  return `${body}.${sign(body)}`;
}

export const agentToken = (tenant: Tenant) => clientCredentials(`agent-${tenant}`, CLIENTS[`agent-${tenant}`].secret);

export function verify(token: string, scope: Scope): Claims {
  const [body, mac] = token.split(".");
  const want = sign(body ?? "");
  if (!mac || mac.length !== want.length || !timingSafeEqual(Buffer.from(mac), Buffer.from(want))) throw new Error("invalid_token");
  const claims = JSON.parse(Buffer.from(body, "base64url").toString()) as Claims;
  if (claims.exp < Date.now() / 1000) throw new Error("token_expired");
  if (!claims.scopes.includes(scope)) throw new Error("insufficient_scope");
  return claims;
}

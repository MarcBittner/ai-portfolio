import { createHash, createHmac, timingSafeEqual } from "node:crypto";
import { readGrants, type Grant } from "./grants.ts";

export const AUDIENCE = "urn:platform:graphql-api";
export const ISSUER = "https://tokens.platform.example";
export const TOKEN_SECONDS = 300;
export const DETAIL = "graph_permission";

export interface Detail { type: string; locations: string[]; actions: string[]; kind: string; resources: string[]; [more: string]: unknown }
export const toDetails = (grants: Grant[]): Detail[] =>
  grants.map((g) => ({ type: DETAIL, locations: [AUDIENCE], actions: [g.action], kind: g.kind, resources: g.resources }));
export const fromDetails = (details: unknown): Grant[] =>
  (Array.isArray(details) ? details : []).filter((d) => d?.type === DETAIL && Array.isArray(d.actions))
    .flatMap((d: Detail) => readGrants(d.actions.map((action) => ({ action, kind: d.kind, resources: d.resources }))));

/** Is every right in `want` part of what is held? Used when a client asks for less than it has. */
export function within(held: Grant[], want: Grant): boolean {
  return held.some((h) => {
    if (h.action !== "*" && h.action !== want.action) return false;
    if (h.kind === "all") return true;
    if (want.kind === "all") return false;
    const wide = h.kind === "environment" || h.kind === "prefix";
    if (want.kind === "environment" || want.kind === "prefix") return wide && want.resources.every((r) => h.resources.some((p) => r.startsWith(p)));
    return want.resources.every((r) => (wide ? h.resources.some((p) => r.startsWith(p)) : h.resources.includes(r)));
  }) || ((want.kind === "one" || want.kind === "list") && want.resources.length > 1 && want.resources.every((r) => within(held, { ...want, kind: "one", resources: [r] })));
}

/** A key is `<organisation>.<name>.<secret>`. The secret comes from one demo secret, so the callers can hold it and the database need not. */
export const secretFor = (demoSecret: string, keyId: string) => createHmac("sha256", demoSecret).update(keyId).digest("base64url").slice(0, 32);
export const hashSecret = (secret: string) => createHash("sha256").update(secret).digest("hex");
export function sameSecret(secret: string, hash: string): boolean {
  const a = Buffer.from(hashSecret(secret)), b = Buffer.from(hash);
  return a.length === b.length && timingSafeEqual(a, b);
}

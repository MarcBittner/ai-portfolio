import { createHmac, timingSafeEqual } from "node:crypto";

export const ISSUER = "https://idp.demo.invalid";
export const AUDIENCE = "platform-api";

export type Claims = { iss: string; aud: string; sub: string; tenant: string; scope: string; exp: number };
export type Verified = { ok: true; claims: Claims } | { ok: false; reason: string };

const enc = (v: unknown) => Buffer.from(JSON.stringify(v)).toString("base64url");
const mac = (data: string, secret: string) => createHmac("sha256", secret).update(data).digest();

export function sign(claims: Claims, secret: string, header: Record<string, unknown> = { alg: "HS256", typ: "JWT" }): string {
  const data = `${enc(header)}.${enc(claims)}`;
  return `${data}.${mac(data, secret).toString("base64url")}`;
}

export function verify(token: string, secret: string, nowSeconds: number): Verified {
  const parts = token.split(".");
  if (parts.length !== 3) return { ok: false, reason: "malformed token" };
  let header: any;
  let claims: any;
  try {
    header = JSON.parse(Buffer.from(parts[0], "base64url").toString());
    claims = JSON.parse(Buffer.from(parts[1], "base64url").toString());
  } catch {
    return { ok: false, reason: "malformed token" };
  }
  if (header?.alg !== "HS256") return { ok: false, reason: `algorithm ${String(header?.alg)} is not accepted` };
  const given = Buffer.from(parts[2], "base64url");
  const want = mac(`${parts[0]}.${parts[1]}`, secret);
  if (given.length !== want.length || !timingSafeEqual(given, want)) return { ok: false, reason: "bad signature" };
  if (claims?.iss !== ISSUER) return { ok: false, reason: "wrong issuer" };
  if (claims?.aud !== AUDIENCE) return { ok: false, reason: "wrong audience" };
  if (typeof claims?.exp !== "number" || claims.exp <= nowSeconds) return { ok: false, reason: "token expired" };
  if (typeof claims?.tenant !== "string" || !/^[a-z0-9-]{3,32}$/.test(claims.tenant)) {
    return { ok: false, reason: "missing or invalid tenant claim" };
  }
  if (typeof claims?.scope !== "string" || typeof claims?.sub !== "string") return { ok: false, reason: "missing scope or subject" };
  return { ok: true, claims: claims as Claims };
}

import { createHmac, randomBytes, timingSafeEqual } from "node:crypto";

export type Role = "clerk" | "supervisor" | "security_officer";
export interface Claims { sub: string; name: string; groups: Role[]; iat: number; exp: number }

export const USERS: Record<string, { name: string; groups: Role[] }> = {
  "ana.clerk": { name: "Ana (pay clerk)", groups: ["clerk"] },
  "sam.super": { name: "Sam (pay supervisor)", groups: ["clerk", "supervisor"] },
  "rae.sec": { name: "Rae (security officer)", groups: ["security_officer"] },
};

const SECRET = process.env.TOKEN_SECRET ?? randomBytes(32).toString("hex");
const b64 = (v: Buffer | string) => Buffer.from(v).toString("base64url");
const sign = (data: string) => createHmac("sha256", SECRET).update(data).digest();

export function issue(sub: string, now = Date.now(), ttlSec = 900): string | undefined {
  const u = USERS[sub];
  if (!u) return undefined;
  const claims: Claims = { sub, name: u.name, groups: u.groups, iat: Math.floor(now / 1000), exp: Math.floor(now / 1000) + ttlSec };
  const head = `${b64(JSON.stringify({ alg: "HS256", typ: "JWT" }))}.${b64(JSON.stringify(claims))}`;
  return `${head}.${b64(sign(head))}`;
}

export function verify(header: string | undefined, now = Date.now()): Claims | undefined {
  const token = header?.startsWith("Bearer ") ? header.slice(7) : "";
  const [h, p, s] = token.split(".");
  if (!h || !p || !s) return undefined;
  const want = sign(`${h}.${p}`);
  const got = Buffer.from(s, "base64url");
  if (got.length !== want.length || !timingSafeEqual(got, want)) return undefined;
  try {
    const claims = JSON.parse(Buffer.from(p, "base64url").toString()) as Claims;
    return claims.exp * 1000 > now ? claims : undefined;
  } catch {
    return undefined;
  }
}

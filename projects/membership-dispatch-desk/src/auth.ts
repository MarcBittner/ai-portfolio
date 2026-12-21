import { createHmac, randomBytes, timingSafeEqual } from "node:crypto";

export type Role = "member" | "dispatcher" | "handyman" | "ops_lead";
export interface Claims { sub: string; name: string; groups: Role[]; iat: number; exp: number }

export const USERS: Record<string, { name: string; groups: Role[] }> = {
  "mia.member": { name: "Mia (member)", groups: ["member"] },
  "dan.dispatch": { name: "Dan (dispatcher)", groups: ["dispatcher"] },
  "hank.handy": { name: "Hank (handyman)", groups: ["handyman"] },
  "hal.handy": { name: "Hal (handyman)", groups: ["handyman"] },
  "olive.ops": { name: "Olive (ops lead)", groups: ["dispatcher", "ops_lead"] },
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

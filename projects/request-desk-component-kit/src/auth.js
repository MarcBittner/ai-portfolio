import { createHmac, timingSafeEqual } from "node:crypto";

const SECRET = process.env.TOKEN_SECRET || "demo-only-signing-key";
const b64 = (o) => Buffer.from(JSON.stringify(o)).toString("base64url");

export const USERS = {
  ana: { name: "Ana (requester)", role: "requester" },
  raj: { name: "Raj (engineer)", role: "engineer" },
  mei: { name: "Mei (security reviewer)", role: "security" },
};

const sign = (body) => createHmac("sha256", SECRET).update(body).digest("base64url");

export function issueToken(userId, now = Date.now(), ttlSec = 3600) {
  const user = USERS[userId];
  if (!user) return null;
  const body = `${b64({ alg: "HS256", typ: "JWT" })}.${b64({ sub: userId, role: user.role, name: user.name, exp: Math.floor(now / 1000) + ttlSec })}`;
  return `${body}.${sign(body)}`;
}

export function verifyToken(header, now = Date.now()) {
  const m = /^Bearer (\S+)$/.exec(header || "");
  if (!m) return { error: "missing bearer token" };
  const parts = m[1].split(".");
  if (parts.length !== 3) return { error: "malformed token" };
  const want = Buffer.from(sign(`${parts[0]}.${parts[1]}`));
  const got = Buffer.from(parts[2]);
  if (want.length !== got.length || !timingSafeEqual(want, got)) return { error: "bad signature" };
  let claims;
  try {
    claims = JSON.parse(Buffer.from(parts[1], "base64url").toString());
  } catch {
    return { error: "malformed token" };
  }
  if (claims.exp * 1000 <= now) return { error: "token expired" };
  return { claims };
}

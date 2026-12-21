import { createHmac, randomBytes, timingSafeEqual } from "node:crypto";

const SECRET = process.env.TOKEN_SECRET || randomBytes(32).toString("hex");
export const ISSUER = "https://login.example.invalid/tenant-demo/v2.0";
export const AUDIENCE = "graph.example.invalid";

const b64 = (o) => Buffer.from(JSON.stringify(o)).toString("base64url");
const mac = (data) => createHmac("sha256", SECRET).update(data).digest();

export function sign(claims, nowSec = Math.floor(Date.now() / 1000), ttl = 600) {
  const head = b64({ alg: "HS256", typ: "JWT" });
  const body = b64({ iss: ISSUER, aud: AUDIENCE, iat: nowSec, exp: nowSec + ttl, ...claims });
  return `${head}.${body}.${mac(`${head}.${body}`).toString("base64url")}`;
}

export function verify(token, nowSec = Math.floor(Date.now() / 1000)) {
  const parts = String(token || "").split(".");
  if (parts.length !== 3) return { ok: false, reason: "malformed token" };
  const given = Buffer.from(parts[2], "base64url");
  const want = mac(`${parts[0]}.${parts[1]}`);
  if (given.length !== want.length || !timingSafeEqual(given, want)) return { ok: false, reason: "bad signature" };
  let claims;
  try {
    claims = JSON.parse(Buffer.from(parts[1], "base64url").toString());
  } catch {
    return { ok: false, reason: "malformed token" };
  }
  if (claims.iss !== ISSUER || claims.aud !== AUDIENCE) return { ok: false, reason: "wrong issuer or audience" };
  if (claims.exp <= nowSec) return { ok: false, reason: "token expired" };
  return { ok: true, claims };
}

export const CLIENTS = {
  "flow-runtime": { secret: "demo-secret", allowed: ["ChatMessage.Send", "Sites.ReadWrite.All"] },
};

export function issueToken({ client_id, client_secret, scope }, nowSec) {
  const c = CLIENTS[client_id];
  if (!c || c.secret !== client_secret) return { error: "invalid_client" };
  const wanted = String(scope || "").split(/\s+/).filter(Boolean);
  const bad = wanted.filter((s) => !c.allowed.includes(s));
  if (!wanted.length || bad.length) return { error: "invalid_scope", scopes: bad };
  return { access_token: sign({ azp: client_id, scp: wanted.join(" ") }, nowSec), token_type: "Bearer", expires_in: 600, scope: wanted.join(" ") };
}

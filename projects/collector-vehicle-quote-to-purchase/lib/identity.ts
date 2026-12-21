import { createHash, createHmac, randomBytes, timingSafeEqual } from "node:crypto";

// Simulated OpenID Provider for the guided demo. No real identity provider or account is contacted.
export const ISSUER = "https://identity.demo.invalid/oidc";
export const AUDIENCE = "collector-quote-web";
export const SCOPES = ["openid", "profile", "email"] as const;
export const TOKEN_TTL_SECONDS = 300;

// Demo-only signing key derived from a fixed label: nothing secret exists behind it.
const DEMO_SIGNING_KEY = createHash("sha256").update("simulated-oidc-provider-demo-key-v1").digest();

export type IdClaims = {
  iss: string;
  aud: string;
  sub: string;
  email: string;
  email_verified: boolean;
  name: string;
  iat: number;
  exp: number;
  nonce: string;
  scope: string;
};

export type ClaimCheck = { name: string; ok: boolean; detail: string };

const b64url = (b: Buffer | string): string => Buffer.from(b).toString("base64url");

export function pkceChallenge(verifier: string): string {
  return b64url(createHash("sha256").update(verifier).digest());
}

function sign(input: string): string {
  return b64url(createHmac("sha256", DEMO_SIGNING_KEY).update(input).digest());
}

export function issueIdToken(claims: Omit<IdClaims, "iss" | "aud">, ttlSeconds = TOKEN_TTL_SECONDS): string {
  const header = b64url(JSON.stringify({ alg: "HS256", typ: "JWT" }));
  const payload = b64url(JSON.stringify({ ...claims, iss: ISSUER, aud: AUDIENCE }));
  return `${header}.${payload}.${sign(`${header}.${payload}`)}`;
}

export function verifyIdToken(token: string, nowSeconds = Math.floor(Date.now() / 1000)): { ok: boolean; checks: ClaimCheck[]; claims?: IdClaims } {
  const checks: ClaimCheck[] = [];
  const parts = token.split(".");
  if (parts.length !== 3) {
    return { ok: false, checks: [{ name: "format", ok: false, detail: "token is not a three-part JWT" }] };
  }
  const [headerB64, payloadB64, sigB64] = parts;
  let header: { alg?: string } = {};
  let claims: Partial<IdClaims> = {};
  try {
    header = JSON.parse(Buffer.from(headerB64, "base64url").toString("utf8"));
    claims = JSON.parse(Buffer.from(payloadB64, "base64url").toString("utf8"));
  } catch {
    return { ok: false, checks: [{ name: "format", ok: false, detail: "token could not be decoded" }] };
  }
  checks.push({ name: "alg", ok: header.alg === "HS256", detail: `header alg is ${header.alg ?? "missing"}` });
  const expected = Buffer.from(sign(`${headerB64}.${payloadB64}`));
  const actual = Buffer.from(sigB64);
  const sigOk = expected.length === actual.length && timingSafeEqual(expected, actual);
  checks.push({ name: "signature", ok: sigOk, detail: sigOk ? "HMAC-SHA256 matches" : "signature does not match" });
  checks.push({ name: "issuer", ok: claims.iss === ISSUER, detail: `iss ${claims.iss ?? "missing"}` });
  checks.push({ name: "audience", ok: claims.aud === AUDIENCE, detail: `aud ${claims.aud ?? "missing"}` });
  const exp = Number(claims.exp ?? 0);
  const expOk = exp > nowSeconds;
  checks.push({ name: "expiry", ok: expOk, detail: expOk ? `expires in ${exp - nowSeconds}s` : "token is expired" });
  const iat = Number(claims.iat ?? 0);
  const iatOk = iat <= nowSeconds + 60;
  checks.push({ name: "issued-at", ok: iatOk, detail: iatOk ? "issued at or before now" : "issued in the future" });
  const ok = checks.every((c) => c.ok);
  return ok ? { ok, checks, claims: claims as IdClaims } : { ok, checks };
}

export type FlowStep = { step: string; detail: string; ok: boolean };

export type FlowResult =
  | { ok: true; steps: FlowStep[]; claims: IdClaims; idToken: string; checks: ClaimCheck[] }
  | { ok: false; steps: FlowStep[]; error: string };

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function validateIdentityInput(raw: unknown): { email?: string; name?: string; error?: string } {
  const o = (raw ?? {}) as Record<string, unknown>;
  const email = typeof o.email === "string" ? o.email.trim().toLowerCase() : "";
  const name = typeof o.name === "string" ? o.name.trim() : "";
  if (!EMAIL_RE.test(email)) return { error: "email: enter a valid email address" };
  if (name.length < 2) return { error: "name: enter your full name" };
  return { email, name };
}

// Authorization code flow with PKCE (S256), abbreviated to one round trip for the demo.
export function simulateOidcFlow(email: string, name: string, nowSeconds = Math.floor(Date.now() / 1000)): FlowResult {
  email = email.trim().toLowerCase();
  name = name.trim();
  const steps: FlowStep[] = [];
  const verifier = b64url(randomBytes(32));
  const challenge = pkceChallenge(verifier);
  const code = b64url(randomBytes(16));
  const storedChallenge = challenge;
  steps.push({ step: "authorize", detail: `GET ${ISSUER}/authorize?response_type=code&client_id=${AUDIENCE}&scope=${SCOPES.join(" ")}&code_challenge_method=S256 -> 302 with code ${code.slice(0, 6)}... and state`, ok: true });

  // Token endpoint: the provider only accepts the code when the verifier hashes to the stored challenge.
  const pkceOk = pkceChallenge(verifier) === storedChallenge;
  if (!pkceOk || code.length < 16) {
    steps.push({ step: "token", detail: "PKCE check failed", ok: false });
    return { ok: false, steps, error: "pkce_failed" };
  }
  steps.push({ step: "token", detail: "POST /token with authorization_code + code_verifier: S256 verifier matches code_challenge", ok: true });

  const sub = "sub_" + createHash("sha256").update(email).digest("hex").slice(0, 12);
  const claims: IdClaims = {
    iss: ISSUER,
    aud: AUDIENCE,
    sub,
    email,
    email_verified: true,
    name,
    iat: nowSeconds,
    exp: nowSeconds + TOKEN_TTL_SECONDS,
    nonce: b64url(randomBytes(12)),
    scope: SCOPES.join(" "),
  };
  const idToken = issueIdToken({ sub, email, email_verified: true, name, iat: claims.iat, exp: claims.exp, nonce: claims.nonce, scope: claims.scope });
  const verified = verifyIdToken(idToken, nowSeconds);
  if (!verified.ok) {
    steps.push({ step: "verify", detail: "ID token verification failed", ok: false });
    return { ok: false, steps, error: "id_token_invalid" };
  }
  steps.push({ step: "verify", detail: `ID token verified: alg, signature, issuer, audience, expiry (${TOKEN_TTL_SECONDS}s) and issued-at all pass`, ok: true });
  return { ok: true, steps, claims: verified.claims as IdClaims, idToken, checks: verified.checks };
}

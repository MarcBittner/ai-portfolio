import { createHmac, randomBytes, scryptSync, timingSafeEqual, createHash } from "node:crypto";

export type Role = "owner" | "manager" | "cashier" | "support";
export const PERMISSIONS: Record<Role, string[]> = {
  owner: ["orders:read", "orders:write", "menu:write", "payouts:read", "staff:manage", "billing:manage"],
  manager: ["orders:read", "orders:write", "menu:write", "payouts:read", "staff:manage"],
  cashier: ["orders:read", "orders:write"],
  support: ["orders:read", "tenant:impersonate"],
};

export class AuthError extends Error {
  status: number;
  code: string;
  constructor(status: number, message: string, code: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

interface User { id: string; email: string; tenant: string; role: Role; hash: Buffer; salt: Buffer }
interface Family { id: string; userId: string; current: string; used: Set<string>; revoked: boolean }
interface Key { kid: string; secret: Buffer; state: "active" | "verify-only" | "retired" }
export interface AuditEvent { t: number; event: string; detail: string }

const b64 = (b: Buffer | string) => Buffer.from(b).toString("base64url");
const sha = (s: string) => createHash("sha256").update(s).digest("hex");
const ACCESS_TTL_S = 300;

export class AuthService {
  users = new Map<string, User>();
  families = new Map<string, Family>();
  refreshIndex = new Map<string, string>();
  keys: Key[] = [];
  audit: AuditEvent[] = [];
  counters = { login_ok: 0, login_fail: 0, refresh_ok: 0, refresh_reuse: 0, authorize_allow: 0, authorize_deny: 0, token_rejected: 0 };
  clients = new Map<string, { secret: string; scopes: string[] }>([
    ["svc-kitchen-printer", { secret: "demo-printer-secret", scopes: ["orders:read"] }],
    ["svc-payout-worker", { secret: "demo-payout-secret", scopes: ["orders:read", "payouts:read"] }],
  ]);
  now = () => Math.floor(Date.now() / 1000);
  clock = 0;

  constructor() {
    this.reset();
  }

  reset() {
    this.clock = 0;
    this.users.clear();
    this.families.clear();
    this.refreshIndex.clear();
    this.audit = [];
    for (const k of Object.keys(this.counters)) (this.counters as any)[k] = 0;
    this.keys = [{ kid: "k1", secret: randomBytes(32), state: "active" }];
    const seed: [string, string, Role][] = [
      ["dana@corner-diner.example", "owner", "owner"],
      ["lee@corner-diner.example", "manager", "manager"],
      ["sam@corner-diner.example", "cashier", "cashier"],
      ["pat@harbor-tacos.example", "owner", "owner"],
      ["kai@support.internal.example", "support", "support"],
    ];
    for (const [email, pw, role] of seed) {
      const salt = randomBytes(16);
      const tenant = email.includes("harbor") ? "harbor-tacos" : email.includes("support") ? "internal" : "corner-diner";
      this.users.set(email, { id: "u_" + sha(email).slice(0, 8), email, tenant, role, salt, hash: scryptSync(pw, salt, 32) });
    }
    this.log("reset", "demo state reloaded; signing key k1 active");
  }

  log(event: string, detail: string) {
    this.audit.push({ t: this.now() + this.clock, event, detail });
    if (this.audit.length > 200) this.audit.shift();
  }

  private t() {
    return this.now() + this.clock;
  }

  advance(seconds: number) {
    this.clock += Math.min(Math.max(0, seconds), 3600);
    this.log("clock", `+${seconds}s (simulated)`);
    return { clockOffsetS: this.clock };
  }

  private sign(claims: Record<string, unknown>) {
    const key = this.keys.find((k) => k.state === "active")!;
    const head = b64(JSON.stringify({ alg: "HS256", typ: "JWT", kid: key.kid }));
    const payload = b64(JSON.stringify(claims));
    const sig = createHmac("sha256", key.secret).update(`${head}.${payload}`).digest("base64url");
    return `${head}.${payload}.${sig}`;
  }

  verify(token: string): Record<string, any> {
    const parts = token.split(".");
    const reject = (code: string, msg: string): never => {
      this.counters.token_rejected++;
      this.log("token_rejected", code);
      throw new AuthError(401, msg, code);
    };
    if (parts.length !== 3) return reject("malformed", "not a token");
    let head: any, claims: any;
    try {
      head = JSON.parse(Buffer.from(parts[0], "base64url").toString());
      claims = JSON.parse(Buffer.from(parts[1], "base64url").toString());
    } catch {
      return reject("malformed", "not a token");
    }
    if (head.alg !== "HS256") return reject("bad_alg", "algorithm not allowed");
    const key = this.keys.find((k) => k.kid === head.kid && k.state !== "retired");
    if (!key) return reject("unknown_kid", "signing key retired or unknown");
    const want = createHmac("sha256", key.secret).update(`${parts[0]}.${parts[1]}`).digest();
    const got = Buffer.from(parts[2], "base64url");
    if (got.length !== want.length || !timingSafeEqual(got, want)) return reject("bad_signature", "signature does not match");
    if (claims.exp <= this.t()) return reject("expired", "token expired");
    return claims;
  }

  private mint(u: User, familyId: string) {
    const iat = this.t();
    const access = this.sign({ sub: u.id, tenant: u.tenant, role: u.role, fam: familyId, iat, exp: iat + ACCESS_TTL_S });
    return access;
  }

  private newRefresh(fam: Family) {
    const tok = "rt_" + randomBytes(18).toString("base64url");
    fam.current = sha(tok);
    fam.used.add(sha(tok));
    this.refreshIndex.set(sha(tok), fam.id);
    return tok;
  }

  login(email: string, password: string) {
    const u = this.users.get(String(email));
    const ok = u && timingSafeEqual(scryptSync(String(password), u.salt, 32), u.hash);
    if (!u || !ok) {
      this.counters.login_fail++;
      this.log("login_failed", String(email).slice(0, 60));
      throw new AuthError(401, "wrong email or password", "bad_credentials");
    }
    const fam: Family = { id: "f_" + randomBytes(5).toString("hex"), userId: u.email, current: "", used: new Set(), revoked: false };
    this.families.set(fam.id, fam);
    const refresh = this.newRefresh(fam);
    this.counters.login_ok++;
    this.log("login", `${u.email} (${u.role}, ${u.tenant}) session ${fam.id}`);
    return { access_token: this.mint(u, fam.id), refresh_token: refresh, expires_in: ACCESS_TTL_S, session: fam.id };
  }

  refresh(token: string) {
    const h = sha(String(token));
    const famId = this.refreshIndex.get(h);
    const fam = famId && this.families.get(famId);
    if (!fam) throw new AuthError(401, "unknown refresh token", "unknown_refresh");
    if (fam.revoked) throw new AuthError(401, "session was revoked", "session_revoked");
    if (fam.current !== h) {
      fam.revoked = true;
      this.counters.refresh_reuse++;
      this.log("refresh_reuse_detected", `session ${fam.id} revoked: an already-rotated refresh token was presented`);
      throw new AuthError(401, "refresh token reuse detected; the whole session is revoked", "refresh_reuse");
    }
    const u = this.users.get(fam.userId)!;
    const next = this.newRefresh(fam);
    this.counters.refresh_ok++;
    this.log("refresh", `session ${fam.id} rotated`);
    return { access_token: this.mint(u, fam.id), refresh_token: next, expires_in: ACCESS_TTL_S, session: fam.id };
  }

  logout(access: string) {
    const c = this.verify(access);
    const fam = this.families.get(c.fam);
    if (fam) fam.revoked = true;
    this.log("logout", `session ${c.fam}`);
    return { revoked: c.fam };
  }

  authorize(access: string, action: string, tenant: string) {
    const c = this.verify(access);
    const fam = this.families.get(c.fam);
    if (fam?.revoked) {
      this.counters.token_rejected++;
      throw new AuthError(401, "session was revoked", "session_revoked");
    }
    const deny = (reason: string) => {
      this.counters.authorize_deny++;
      this.log("deny", `${c.role}@${c.tenant} ${action} on ${tenant}: ${reason}`);
      return { allowed: false, reason, role: c.role, tenant: c.tenant };
    };
    if (c.scope) {
      return c.scope.includes(action) ? this.allow(c, action, tenant, "scope") : deny(`service scope lacks ${action}`);
    }
    const perms = PERMISSIONS[c.role as Role] ?? [];
    if (!perms.includes(action)) return deny(`role ${c.role} has no ${action}`);
    if (c.tenant !== tenant && action !== "tenant:impersonate" && c.role !== "support") return deny(`token is for tenant ${c.tenant}, not ${tenant}`);
    if (c.role === "support" && c.tenant !== tenant && action !== "orders:read") return deny("support may only read other tenants");
    return this.allow(c, action, tenant, `role ${c.role}`);
  }

  private allow(c: Record<string, any>, action: string, tenant: string, via: string) {
    this.counters.authorize_allow++;
    this.log("allow", `${c.sub} ${action} on ${tenant} via ${via}`);
    return { allowed: true, via, role: c.role, tenant: c.tenant };
  }

  serviceToken(clientId: string, secret: string, scopes: string[]) {
    const c = this.clients.get(String(clientId));
    if (!c || c.secret !== secret) {
      this.counters.login_fail++;
      this.log("service_auth_failed", String(clientId).slice(0, 40));
      throw new AuthError(401, "bad client credentials", "bad_client");
    }
    const granted = scopes.filter((s) => c.scopes.includes(s));
    if (granted.length !== scopes.length) throw new AuthError(403, `client may only request ${c.scopes.join(", ")}`, "scope_exceeds_client");
    const iat = this.t();
    this.log("service_token", `${clientId} scopes ${granted.join(",")}`);
    return { access_token: this.sign({ sub: clientId, tenant: "internal", role: "service", scope: granted, iat, exp: iat + 120 }), expires_in: 120 };
  }

  rotateKey() {
    for (const k of this.keys) if (k.state === "active") k.state = "verify-only";
    const kid = "k" + (this.keys.length + 1);
    this.keys.push({ kid, secret: randomBytes(32), state: "active" });
    this.log("key_rotated", `${kid} active; previous keys verify-only`);
    return this.keyStatus();
  }

  retireOldKeys() {
    for (const k of this.keys) if (k.state === "verify-only") k.state = "retired";
    this.log("key_retired", "verify-only keys retired");
    return this.keyStatus();
  }

  keyStatus() {
    return this.keys.map(({ kid, state }) => ({ kid, state }));
  }

  state() {
    return { keys: this.keyStatus(), counters: this.counters, audit: this.audit.slice(-40).reverse(), clockOffsetS: this.clock, sessions: [...this.families.values()].map((f) => ({ id: f.id, user: f.userId, revoked: f.revoked })) };
  }
}

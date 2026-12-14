import assert from "node:assert/strict";
import { test } from "node:test";
import { AuthError, AuthService } from "../src/auth.ts";

const code = (f: () => unknown) => {
  try {
    f();
  } catch (e) {
    return (e as AuthError).code;
  }
  return "no error";
};

test("login issues a verifiable token and rejects a wrong password", () => {
  const s = new AuthService();
  const t = s.login("sam@corner-diner.example", "cashier");
  assert.equal(s.verify(t.access_token).role, "cashier");
  assert.equal(code(() => s.login("sam@corner-diner.example", "nope")), "bad_credentials");
  assert.equal(s.counters.login_fail, 1);
});

test("roles gate actions and tenants are isolated", () => {
  const s = new AuthService();
  const cashier = s.login("sam@corner-diner.example", "cashier").access_token;
  assert.equal(s.authorize(cashier, "orders:write", "corner-diner").allowed, true);
  assert.equal(s.authorize(cashier, "payouts:read", "corner-diner").allowed, false);
  const owner = s.login("dana@corner-diner.example", "owner").access_token;
  assert.equal(s.authorize(owner, "orders:read", "harbor-tacos").allowed, false);
  const support = s.login("kai@support.internal.example", "support").access_token;
  assert.equal(s.authorize(support, "orders:read", "harbor-tacos").allowed, true);
  assert.equal(s.authorize(support, "orders:write", "harbor-tacos").allowed, false);
});

test("refresh rotates, and reuse of a rotated token revokes the session", () => {
  const s = new AuthService();
  const a = s.login("lee@corner-diner.example", "manager");
  const b = s.refresh(a.refresh_token);
  assert.notEqual(a.refresh_token, b.refresh_token);
  assert.equal(code(() => s.refresh(a.refresh_token)), "refresh_reuse");
  assert.equal(code(() => s.refresh(b.refresh_token)), "session_revoked");
  assert.equal(code(() => s.authorize(b.access_token, "orders:read", "corner-diner")), "session_revoked");
  assert.equal(s.counters.refresh_reuse, 1);
});

test("access tokens expire", () => {
  const s = new AuthService();
  const t = s.login("dana@corner-diner.example", "owner").access_token;
  s.advance(301);
  assert.equal(code(() => s.verify(t)), "expired");
});

test("key rotation: old tokens verify during overlap, fail once the key is retired", () => {
  const s = new AuthService();
  const old = s.login("dana@corner-diner.example", "owner").access_token;
  s.rotateKey();
  assert.equal(s.verify(old).role, "owner");
  const fresh = s.login("dana@corner-diner.example", "owner").access_token;
  assert.equal(JSON.parse(Buffer.from(fresh.split(".")[0], "base64url").toString()).kid, "k2");
  s.retireOldKeys();
  assert.equal(code(() => s.verify(old)), "unknown_kid");
  assert.equal(s.verify(fresh).role, "owner");
});

test("tampered and alg-none tokens are rejected", () => {
  const s = new AuthService();
  const t = s.login("sam@corner-diner.example", "cashier").access_token.split(".");
  const forged = Buffer.from(JSON.stringify({ ...JSON.parse(Buffer.from(t[1], "base64url").toString()), role: "owner" })).toString("base64url");
  assert.equal(code(() => s.verify(`${t[0]}.${forged}.${t[2]}`)), "bad_signature");
  const none = Buffer.from(JSON.stringify({ alg: "none", kid: "k1" })).toString("base64url");
  assert.equal(code(() => s.verify(`${none}.${t[1]}.`)), "bad_alg");
});

test("service tokens carry only scopes the client holds", () => {
  const s = new AuthService();
  assert.equal(code(() => s.serviceToken("svc-kitchen-printer", "demo-printer-secret", ["payouts:read"])), "scope_exceeds_client");
  assert.equal(code(() => s.serviceToken("svc-kitchen-printer", "wrong", ["orders:read"])), "bad_client");
  const t = s.serviceToken("svc-kitchen-printer", "demo-printer-secret", ["orders:read"]).access_token;
  assert.equal(s.authorize(t, "orders:read", "corner-diner").allowed, true);
  assert.equal(s.authorize(t, "orders:write", "corner-diner").allowed, false);
});

test("logout revokes the session", () => {
  const s = new AuthService();
  const t = s.login("lee@corner-diner.example", "manager");
  s.logout(t.access_token);
  assert.equal(code(() => s.refresh(t.refresh_token)), "session_revoked");
});

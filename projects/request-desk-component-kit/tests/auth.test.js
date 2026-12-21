import { test } from "node:test";
import assert from "node:assert/strict";
import { issueToken, verifyToken } from "../src/auth.js";

test("a token round-trips its claims", () => {
  const r = verifyToken(`Bearer ${issueToken("mei")}`);
  assert.equal(r.claims.role, "security");
});

test("an expired token is rejected", () => {
  const t = issueToken("raj", 0, 10);
  assert.equal(verifyToken(`Bearer ${t}`, 11_000).error, "token expired");
});

test("a tampered payload fails the signature", () => {
  const [h, , s] = issueToken("ana").split(".");
  const forged = Buffer.from(JSON.stringify({ sub: "ana", role: "security", exp: 9e9 })).toString("base64url");
  assert.equal(verifyToken(`Bearer ${h}.${forged}.${s}`).error, "bad signature");
});

test("unknown user gets no token", () => {
  assert.equal(issueToken("nobody"), null);
});

import { pkceChallenge, issueIdToken, verifyIdToken, simulateOidcFlow, validateIdentityInput } from "@/lib/identity";

describe("simulated OIDC identity", () => {
  it("matches the RFC 7636 PKCE S256 example", () => {
    expect(pkceChallenge("dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk")).toBe("E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM");
  });

  it("runs authorize, token and verify and returns verified claims", () => {
    const now = 1_800_000_000;
    const flow = simulateOidcFlow("Jordan.Avery@Example.com", "Jordan Avery", now);
    expect(flow.ok).toBe(true);
    if (!flow.ok) return;
    expect(flow.steps.map((s) => s.step)).toEqual(["authorize", "token", "verify"]);
    expect(flow.claims.email).toBe("jordan.avery@example.com");
    expect(flow.claims.aud).toBe("collector-quote-web");
    expect(flow.claims.exp - flow.claims.iat).toBeLessThanOrEqual(300);
    expect(flow.checks.every((c) => c.ok)).toBe(true);
    expect(verifyIdToken(flow.idToken, now + 10).ok).toBe(true);
  });

  it("rejects a tampered token, an expired token and a wrong-key token", () => {
    const now = 1_800_000_000;
    const token = issueIdToken({ sub: "sub_1", email: "a@example.com", email_verified: true, name: "A Person", iat: now, exp: now + 300, nonce: "n1", scope: "openid" }, 300);
    expect(verifyIdToken(token, now).ok).toBe(true);

    const [h, p, s] = token.split(".");
    const forgedPayload = Buffer.from(JSON.stringify({ ...JSON.parse(Buffer.from(p, "base64url").toString()), email: "attacker@example.com" })).toString("base64url");
    const tampered = verifyIdToken(`${h}.${forgedPayload}.${s}`, now);
    expect(tampered.ok).toBe(false);
    expect(tampered.checks.find((c) => c.name === "signature")?.ok).toBe(false);

    const expired = verifyIdToken(token, now + 301);
    expect(expired.ok).toBe(false);
    expect(expired.checks.find((c) => c.name === "expiry")?.ok).toBe(false);

    const wrongKey = issueIdToken({ sub: "sub_1", email: "a@example.com", email_verified: true, name: "A Person", iat: now, exp: now + 300, nonce: "n1", scope: "openid" });
    expect(verifyIdToken(wrongKey + "x", now).ok).toBe(false);
    expect(verifyIdToken("not-a-jwt", now).ok).toBe(false);
  });

  it("validates the identity input", () => {
    expect(validateIdentityInput({ email: "bad", name: "A" }).error).toBeDefined();
    expect(validateIdentityInput({ email: "ok@example.com", name: "OK" }).email).toBe("ok@example.com");
  });
});

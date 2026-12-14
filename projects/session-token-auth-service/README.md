# session-token-auth-service

An authentication and authorization service for a multi-tenant product, written in TypeScript on Node with no auth framework and no dependencies: login, short-lived access tokens, one-time refresh tokens that detect theft, role-based permissions with tenant isolation, service-to-service tokens, and signing-key rotation. Every decision is written to an audit log and counted, so the page doubles as the health view an on-call engineer would watch.

**Live:** https://session-token-auth-service.demo.tanglement.ai · fictional restaurant tenants and staff; nothing is real.

## Try this (about three minutes)

1. **Sign in** as the cashier, then **Authorize** `payouts:read` on `corner-diner`: denied, the role lacks it. Try `orders:write`: allowed. Switch the tenant to `harbor-tacos`: denied, the token belongs to another tenant.
2. **Sign in as support**: it may read orders in any tenant but cannot write there.
3. **Refresh** twice, then **Replay the previous refresh token**. The service treats a reused one-time token as theft, revokes the whole session, and the next refresh with even the newest token fails with `session_revoked`. The audit log shows `refresh_reuse_detected`.
4. **Advance clock 301 s** and check an action: the access token has expired.
5. **Service-to-service**: the printer client gets `orders:read`; asking for `payouts:read` is refused because the client does not hold that scope.
6. **Rotate key**: tokens signed with the old key still verify while it is verify-only. **Retire old keys** and the same token fails with `unknown_kid`.

## Why it is built this way

- **Refresh tokens are stored hashed and rotate on every use.** Reuse revokes the session family, which limits what a stolen refresh token is worth.
- **Access tokens are short and self-contained;** revocation is checked against the session on every authorize call.
- **Verification is strict:** only HS256 is accepted (`alg: none` and tampered claims are rejected), the key id must be known and not retired, expiry is enforced.
- **Key rotation has an overlap window** (active, verify-only, retired) so a rotation does not log everyone out.
- **Permissions are data** (a role table), enforced with tenant checks in one function that the tests cover.

## Technical details

Node 22 with native TypeScript, `node:crypto` (HMAC-SHA256, scrypt, timing-safe compares), `node:test`. Run `npm test` and `npm run typecheck`; the Docker build runs both before producing the image. State is in memory and resets with the Reset button. Signing here is symmetric to keep the demo dependency-free; a multi-service deployment would use asymmetric keys and a JWKS endpoint.

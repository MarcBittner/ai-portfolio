# sso-config-debugger-java

When an employee at an enterprise customer cannot sign in, the cause is almost always one wrong value in that customer's identity-provider setup. This debugger takes the customer's OIDC, SAML and SCIM settings, checks each against the rules the standards and the common identity providers (Okta, Entra ID, Ping) actually enforce, and says what is broken, why it breaks sign-in and how to fix it.

**Live:** https://sso-config-debugger-java.demo.tanglement.ai (three fictional customers; nothing real).

## Try this (about two minutes)

1. Press **Customer 1** then **Diagnose**: an Okta OIDC app. Sign-in is BROKEN. The issuer differs from the discovery document by a trailing slash, the redirect URI is not an exact registered match, a public client sends `plain` instead of S256 PKCE, and the implicit flow is enabled. Access tokens last 24 hours and refresh tokens never rotate (warnings).
2. Press **Customer 2**: SAML and SCIM from Entra ID. The assertion arrived 5 minutes after it expired, the recipient is `http` while the ACS URL is `https`, the signing certificate expires in 15 days, and SCIM sends `active` as the string "True" and a capitalised PATCH op.
3. Press **Customer 3**: a healthy Ping OIDC setup, every check passes. Edit a value and diagnose again.

## Why this fits an enterprise identity engineering role

Identity work for B2B customers is mostly production debugging of other people's SSO setups plus keeping token and session handling safe. The checks mirror that: OAuth 2.0 and OIDC (exact redirects, PKCE, no implicit flow, audience, issuer, algorithm pinning, nonce, token lifetime, refresh rotation, clock skew), SAML (audience, ACS, signature, validity window with skew, certificate roll) and SCIM provisioning (schemas, boolean coercion, primary email, PATCH op case, externalId matching).

## Technical details

- Java 21, Spring Boot 3.3, Gradle, Jackson. Tests: `gradle test` (JUnit 5, MockMvc).
- `Check.java` holds the rules as plain code; each finding carries the observed value, the reason and the fix.
- `GET /api/sample`, `POST /api/diagnose`, `GET /health`. All data is synthetic and in memory.
- Container: `Dockerfile`, port from `$PORT`.

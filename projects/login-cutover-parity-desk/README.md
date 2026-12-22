# login-cutover-parity-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://login-cutover-parity-desk-demo.tanglement.dev

![login cutover desk screen](docs/screenshot.png)

A homecare software company has to move agencies and health plans from an old sign-in system to a new one. If the move is wrong, a caregiver cannot clock in, or someone sees health records they should not. This desk moves one organization at a time, and only after every request is decided the same way by the old system and the new one. All organizations, people and clients are invented.

## Try it

1. Press **Reset sample data**. All four organizations show **Old platform** and **not checked**.
2. On **Cedar Family Care**, press **Run parity check**. It turns **blocked**: the coordinator would lose clock-in and gain export of health records.
3. Press **Draft mapping fix with AI**, then **Apply this mapping**. The screen says who wrote the fix. All 48 requests now match and the status is **ready**.
4. Press **Move to new login**. Under **Check one request** pick **Gina (caregiver), Cedar Family Care**, **Clock in and out of a visit**, **J. Whitfield** and press **Check access**: **Allowed**. Tick **Use a token from the old platform** and check again: **Denied**. **Roll back** returns Cedar to the old system.
5. Press **Sign in as Ana**, **Refresh session**, then **Replay the first token**. The whole session is revoked.

## Why it is built this way

- One organization moves at a time, with a rollback button, so the old and new systems run side by side and a mistake reaches only one agency.
- Parity compares decisions, not claim names. It issues a token from each system and asks the same questions of both, so a renamed claim that changes nothing passes and a silent widening of access fails.
- A language model may draft the role mapping, but code accepts it only when the parity check finds no difference. Otherwise a built-in search writes it, and the screen says so. The model sees role names and permissions, never people or clients.
- Access needs both a role and its conditions: same agency or a payer contract, an assigned client, and multi-factor sign-in to export health records.

## Technical details

- C# on .NET 8, ASP.NET Core minimal API. A plain HTML and JavaScript page.
- Tokens are RS256 JWTs signed and validated with Microsoft.IdentityModel. Each issuer has its own key, published at `/legacy-login/.well-known/jwks.json` and `/new-login/.well-known/jwks.json`.
- Refresh tokens rotate on each use. A second use revokes the session.
- State is in memory, shared by visitors, and resets on restart. Signing keys are made at start.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the built-in search is used.
- Tests (xUnit) cover each planted fault, the move and rollback rules, token validation across issuers, refresh reuse and unusable model replies. CI builds with warnings as errors.
- Not included: an identity server product, OpenID Connect or SAML redirect flows, SCIM provisioning, real multi-factor prompts, a database.

```sh
docker build -t login-cutover-parity-desk . && docker run -p 8080:8080 login-cutover-parity-desk
```

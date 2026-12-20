# agent-scoped-access-oidc

How an AI agent should get access to other systems: it never holds a standing password. It proves who it is, asks for exactly the scopes one task needs, receives a token that dies in minutes, and every call is checked against policy. Production deploys and secrets are reachable only when a person's entitlements stand behind the token.

**Live:** https://agent-scoped-access-oidc-demo.tanglement.ai

## Try this (about three minutes)

1. **Discover** the issuer: the OpenID configuration and the public signing keys (JWKS) any API can use to verify tokens.
2. **Agent asks for one scope.** `logs:read` is issued for 10 minutes. Asking for `deploy:prod` is refused: that scope needs a human.
3. **Enforcement on every call.** Checkout logs are allowed. Billing logs are refused although the scope is held, because billing is not one of this agent's services. Deploying with a read-only token is refused for missing scope.
4. **Token exchange.** The agent presents a person's ID token and receives a token whose subject is the person and whose `act` claim is the agent. `dana` lacks the release group and is refused; `sam` gets a 5-minute `deploy:prod` token and the prod deploy is allowed.
5. **Attribute rule.** The support agent can read EU customers only.
6. **Operate it.** Skip the clock ahead and watch a token expire. Revoke a live token and watch it stop working before expiry. Rotate the signing key: old tokens keep verifying, new ones carry the new key id, and the API fetches the key set once.

The audit log on the right records every allow and deny with its reason.

## Why it is built this way

- Short lifetimes, narrow scopes and a deny-by-default API limit what a leaked or misled agent can do.
- Verification is stateless (signature, audience, expiry), so API nodes scale without calling the issuer on every request; only revocation needs a shared list, and the short lifetime bounds how long that list must remember an entry.
- Key rotation publishes the new key before it signs, and the API caches keys by id and refetches only for an unknown id.

## Technical details

- Python 3.11, FastAPI, `cryptography` (RS256 JWTs signed and verified directly). Standards used: OAuth 2.0 client credentials, RFC 8693 token exchange with the `act` claim, OIDC discovery and JWKS.
- Authorization server (`authz.py`), resource server and policy (`resource.py`), invented data (`world.py`). Client scopes are an allow-list; scopes that need a person are listed in `HUMAN_ONLY_SCOPES`; a delegated token carries only the scopes both the agent and the person hold.
- Both servers run in one process: the key fetch is a function call standing in for HTTP, and the clock is simulated by an offset so expiry is visible. Secrets shown in the page are demo values; the keys are generated at start and kept in memory, as is all state.
- `tests/test_flow.py` covers scope, resource rules, human-only scopes, delegation, forged and missing tokens, expiry, revocation and rotation. Run with `./run.sh setup` then `./run.sh test`.

# Claims

- "An agent's own password does not reach production." | src/scoped_access/authz.py:94 | live page: Try it with deploy:prod gave invalid_scope; tests/test_flow.py passed
- "A client credentials request for `deploy:prod` or `vault:read` is refused." | src/scoped_access/world.py:5 | live page and code: both scopes are in HUMAN_ONLY_SCOPES
- "Limit: the demo sign-in takes a user name and no password, so it does not prove a person is there." | src/scoped_access/authz.py:52 | read login(): only the user name is checked
- "Each requested scope must be allowed to the agent and held by the person, or the request is refused." | src/scoped_access/authz.py:88 | live page: As dana refused, As sam issued
- "It lives at most five minutes." | src/scoped_access/authz.py:108 | read min(client ttl, 300)
- "The protected routes check the token before the policy." | src/scoped_access/resource.py:39 | live page: expired and revoked calls refused
- "Signature, issuer, audience, expiry and the revocation list are read for the logs, deploy, customer and vault calls." | src/scoped_access/resource.py:39 | tests/test_flow.py passed
- "A key rotation keeps used access tokens valid at the API." | src/scoped_access/resource.py:28 | tests/test_flow.py rotation test; a reader rotated three times after one use, still allowed
- "Limit: the published list holds the newest two keys, so after two rotations a token whose key the API never fetched is refused." | src/scoped_access/authz.py:45 | a reader rotated twice before first use: unknown-kid
- "A token is issued for 600 seconds." | src/scoped_access/world.py:11 | live page: expires in 600 s

## Not run

Nothing in Try it. Commands were run in a copy of the folder.

## Pictures

Pending; a script adds them.

## Unsure

None.

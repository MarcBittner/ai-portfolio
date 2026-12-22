# agent-credential-broker-go

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://agent-credential-broker-demo.tanglement.dev

![credential broker screen with the audit log filled in](docs/screenshot.png)

A team wants an AI agent to work in its systems, but does not want the agent to hold a password or API key. Here the agent gets a token that lasts five minutes and allows only a few things. A broker checks every call against a written policy, then adds the real secret itself, so the agent never sees it. The people, tickets and deploys are invented.

## Try it

1. Press **Reset**, **Agent asks for ticket access**, **Read tickets**, then **Reply (safe to retry)** twice. The second reply is answered from the first result and `upstream writes` stays at 1.
2. Press **Read payroll**, then **Deploy**. Both are refused with status 403, and the answer says which rule or scope was missing.
3. Press **On behalf of sam (release manager)**, then **Deploy**. It succeeds, and the audit log shows sam as the subject and the agent as the actor. Do the same with **On behalf of dana (support)** and it is refused.
4. Press **Reset**, **Agent asks for ticket access**, **Slow or restore upstream**, then **Send 12 reads**. Calls time out, all three circuit breakers open and the error budget is spent. Press **Slow or restore upstream** again when you are done.
5. Press **Reset**, **Agent asks for ticket access**, **Skip 6 minutes**, then **Read tickets**. The token has expired. **Revoke my token** does the same at once, while **Rotate signing key** leaves live tokens working.

## Why it is built this way

- Calls are denied by default. A call needs a matching rule and the scope, and a deploy also needs a person in the right group, so a new endpoint is closed until someone writes a rule for it.
- Each node checks tokens itself with a cached copy of the public keys. Only revocation needs shared state, and the short lifetime keeps that list small.
- A refusal by policy is a correct answer, so only server errors count against the availability target.
- A circuit breaker stops calling a slow system, so it cannot tie up every node.

## Technical details

- Go 1.22, standard library only. RS256 JWTs, OAuth 2.0 client credentials, RFC 8693 token exchange with the `act` claim, OIDC discovery and JWKS, Prometheus text metrics.
- `token.go` holds keys and verification, `policy.go` the rules, `cluster.go` the upstream, breaker and nodes, `server.go` the endpoints.
- Tests (`go test ./...`) cover scope and policy decisions, expiry, revocation and key rotation, and the breaker, node and idempotency behaviour.
- Not included: the three nodes, the identity provider and the upstream are simulated in one process; state is in memory and shared by all visitors; the client secret shown on the page is a demo value; the failure buttons are open to anyone.

```sh
docker build -t agent-credential-broker-go . && docker run -p 8080:8080 agent-credential-broker-go
```

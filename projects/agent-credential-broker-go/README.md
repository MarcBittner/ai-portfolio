# agent-credential-broker-go

Let an AI agent work in other systems without handing it the password or API key. The agent asks for a few scopes and gets a token that lasts five minutes. A broker checks every call against policy, then attaches the real credential itself. The agent never sees it.

**Live:** https://agent-credential-broker-demo.tanglement.dev

## Try this (about three minutes)

1. **Agent asks for ticket access.** It gets `tickets:read tickets:write`. Read the tickets and reply to one. Reply again: the retry is answered from the first result and nothing is written twice.
2. **Try to go further.** Payroll is refused because no rule allows it. Deploy is refused for missing scope.
3. **Deploy needs a person.** The agent alone is refused. On behalf of `dana` it is refused too. On behalf of `sam`, a release manager, the token names sam as subject and the agent as actor, and the deploy goes through.
4. **Break it.** Slow the upstream and send 12 reads: calls time out, each node's circuit breaker opens, and the error budget goes negative. Stop `node-b` and traffic moves to the other two.
5. **Take access away.** Revoke the token, or skip six minutes. Rotate the signing key: live tokens keep working.

## Design choices

- Deny by default. A call needs a matching rule, the scope, and for deploys a person in the right group.
- Each node verifies tokens itself with a cached copy of the public keys. Only revocation needs shared state, and the short lifetime bounds its size.
- Policy denials are correct answers, so only 5xx responses count against the availability target.
- The breaker stops a slow upstream from tying up every node.

## Technical details

- Go 1.22, standard library only. RS256 JWTs, OAuth 2.0 client credentials, RFC 8693 token exchange with the `act` claim, OIDC discovery and JWKS, Prometheus text metrics.
- `token.go` keys and verification, `policy.go` rules, `cluster.go` upstream, breaker and nodes, `server.go` endpoints.
- Limits of the demo: the three nodes, the identity provider and the upstream are simulated in one process; state is in memory; the client secret shown in the page is a demo value; the admin buttons are open so you can try the failures.

```
go test ./...
go run .        # http://localhost:8080
```

# Claims, for the reviewer

- "The rules decide the findings and the score." | internal/grant/grant.go:72 | POST /grant/lint with client_explanation: findings and score came from the rules
- "Plain code works them out from the proposed permissions, and a model is only asked to write the explanation." | internal/grant/grant.go:72 | read Lint and Explain
- "a caller can send their own in place of it" | cmd/relaytoken/main.go:220 | POST with client_explanation "anything I like": returned as written
- "A token is checked for more than its signature." | internal/token/token.go:215 | hand-signed tokens posted to /token/verify
- "a token with no expiry passes, and an expired token is still accepted for about a minute" | internal/token/token.go:223 | no exp: 200; expired 30 s ago: 200; 90 s: 401
- "The lifetime is held between one minute and 12 hours, and is one hour when none is given." | internal/token/token.go:150 | mint with ttl 0, 5, 999999, -4
- "whoever reaches the service can ask for an admin token" | cmd/relaytoken/main.go:165 | minted on the local server with no sign-in
- "The attacks run against the real verify function." | internal/adversary/adversary.go:54 | read; GET /adversary block_rate 1
- "The table reports 8/8 blocked and says why for each attack." | internal/adversary/adversary.go:54 | live walk: 8/8
- "The risk score is 100." | internal/grant/grant.go:133 | live walk
- "Eight threats to real-time rooms" | internal/threatmodel/threatmodel.go:20 | GET /threat-model: 8 entries
- "anyone can sign a token it accepts" | cmd/relaytoken/main.go:45 | signed by hand with the demo secret: 200
- "verify does not compare the token's issuer with the configured key" | internal/token/token.go:223 | token with issuer "x": 200
- "Needs Go 1.26." | go.mod:3 | go test with go1.26.0: ok

## Not run

- `./run.sh` itself: the tests, the demo and the server were run through go with the same code.
- No model provider was set up.

## Pictures

Pending.

## Unsure

- None.

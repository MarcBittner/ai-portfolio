# Claims checked: graph-token-audit-desk

- "Fixed rules give the findings and the score." | internal/grant/grant.go:174 | step 4 in the app
- "A model only writes the explanation under them." | internal/grant/grant.go:186 | read Explain
- "The page still explains a grant with no model." | internal/llm/llm.go:405 | step 4 with no key: labelled offline
- "A caller can supply the explanation text." | cmd/relaytoken/main.go:222 | posted client_explanation "Totally safe.": returned as is
- "The server labels supplied text as coming from there, without checking." | cmd/relaytoken/main.go:224 | same post
- "The model plays no part in minting or checking tokens." | internal/token/token.go:230 | read token.go: no call to the llm package
- "A check with the room field blank skips the room test." | internal/token/token.go:250 | cleared Room in the app, pressed Verify: allowed
- "Audit log | Shows recent entries and whether the chain holds" | cmd/relaytoken/static/index.html:672 | step 5 in the app
- "Press Run breaker suite. It reports 8 of 8 attacks blocked." | internal/adversary/adversary.go:65 | step 3 in the app
- "Press Lint grant with the values already filled in: a listener grant with no room and a day to live scores 100 for risk." | internal/grant/grant.go:138 | step 4 in the app
- "Signing key: the default key is in the source, so anyone can forge tokens for a default setup." | cmd/relaytoken/main.go:48 | read
- "A lifetime left empty is 1 hour, a request for one second is issued as 1 minute, and 13 hours becomes 12." | internal/token/token.go:136 | posted ttl_seconds 1 and 46800: 1m0s and 12h0m0s
- "Absurdly large numbers can fall back to 1 hour." | cmd/relaytoken/main.go:181 | posted ttl_seconds 10000000000: 1h0m0s
- "Log: kept in memory, up to 200 entries, and lost on restart." | internal/audit/audit.go:13 | read
- "Privacy: there is no sign-in." | cmd/relaytoken/main.go:76 | read the routes

## Not run
- The live address: this session's network does not allow the host. Try it steps 1 to 5 were run on a local copy.
- No model provider and no Ollama were called. The Docker image was not built.

## Pictures
pending

## Unsure

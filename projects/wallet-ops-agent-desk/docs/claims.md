# Claims

Checked against a local build driven with Chromium, with a fake Ethereum node and a fake chat gateway on localhost. The live address and the public Ethereum node were not reachable from the network used.

- "**The model only rewords the reply.**" | agent.go:226 | Ran T-101 with a fake gateway: only the reply and the writer label changed. T-104, T-105 and T-106 did not call it. A reply that said "Your funds moved to 0x999." was used, which is the stated limit.
- "**Model text is checked before it is used.**" | agent.go:222 | Sent seven more replies. Refused: asks for a recovery phrase, "We will refund you.", plain text, JSON without a reply, 800 characters. Accepted: "We'll pay the fee back to you." and "Please send us your twelve words.", which is the stated limit.
- "**A failed lookup goes to a person, not to a guess.**" | agent.go:211 | Ticked the outage box on T-103: 3 attempts, state escalated, "no conclusion about it is drawn". The stored gas price is in tools.go:171.
- "**A reply waits for a person.**" | server.go:155 | Searched the code: "sent" is set only in the decision handler. As a team member the credit was refused, as operations lead it went through. A decision on an escalated ticket answered 409. The role comes from the request body, which is the stated limit.
- "**A rejected draft becomes a release check.**" | server.go:182 | Rejected T-102 and ran the checks: "release blocked", with a failing row named after the reason. `NoLLM: true` in evals.go:40 is the stated limit.
- "Nine fixed cases plus one for each rejected draft" | evals.go:21 | Counted the output of `go run . eval`: nine rows, exit 0.
- "After three attempts the ticket goes to a person, with no guess about the transaction." | tools.go:106 | The tool row reads "3 attempt(s)".

## Not run

- The Try it steps on the live address: the network refused it. They were run on a local build.
- A lookup of a real transaction hash on the public node: the network refused it. A made-up full-length hash was looked up on the fake node and shown as "live Ethereum node".
- A real model: no gateway was available, a fake one was used.
- The `git clone` line: the project was run from an existing checkout.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing.

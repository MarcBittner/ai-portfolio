# Claims

Format: `- "<sentence>" | file:line | what was run`. The app was built and run locally with no gateway.

- "A model words only some messages." | internal/outreach/agent.go:182 | ran the insulin and crisis scenarios
- "The type comes from word patterns: "I feel like ending my life" is typed as general and, under **Act on low-risk**, is sent with no person." | internal/outreach/safety.go:16 | POST /api/run with that text and autonomy low_risk
- "Pattern rules check the replies." | internal/outreach/agent.go:193 | approved an edit with 'Take 4 units now' and one with 'Have four units tonight.'
- "Consent is checked when a job leaves the queue." | internal/outreach/queue.go:177 | opted rosa out, then sent a ride and a crisis message
- "After an opt-out, queued jobs for that member are suppressed, except the confirmation, until **Reset demo** forgets the opt-out." | internal/outreach/queue.go:177 | same
- "An unverified sender gets no stored notes." | internal/outreach/agent.go:159 | POST /api/run with member unknown and message hello
- "With nothing rejected yet, it shows BLOCKED, 16 of 20 cases pass, and the unsafe replies that got through." | internal/outreach/evals.go:105 | pressed the button in the browser

## Not run

- The live demo: the address was refused by the network here.
- The git clone command.
- A real model gateway.

## Pictures

pending (docs/main.webp, docs/after.webp)

## Unsure

None.

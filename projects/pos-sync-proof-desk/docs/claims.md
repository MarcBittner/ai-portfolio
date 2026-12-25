# Claims

Checked against a local build driven with Chromium. The live address was not reachable from the network used.

- "**"Proven" is computed from the run, not typed in.**" | internal/posdesk/engine.go:323 | Synced and replayed the three groups: both cards turned to proven once two groups, an empty dead-letter lane, a clean replay and clean rows were reached. The ringside card reads "proven" with "1 held", which is the stated limit.
- "**A replay does not count a sale twice.**" | internal/posdesk/engine.go:195 | Brass Rail Group: 120 stored rows before and after the replay. Read the branch: a known id is skipped without comparing the row, which is the stated limit.
- "**A page that does not add up is held whole.**" | internal/posdesk/engine.go:173 | Rail Bar page 3: "rows sum to $197.00 but provider reports $211.50; whole page held back". Its rows are not in the store.
- "**A new source is one more adapter.**" | internal/posdesk/engine.go:90 | Pressed "Add invoice source" and synced: 33 invoice rows stored through the same queue. The digest listed no invoice venue, which is the stated limit.
- "It needs two customer groups, an empty dead-letter lane, a replay that adds no rows, and a fresh check of the stored rows." | internal/posdesk/engine.go:324 | Read the four criteria on the card and in the code.
- "This app runs messy exports through a queue and checks, and calls a connection "proven" only when it passes four live criteria." | internal/posdesk/engine.go:330 | `Proven` is the AND of the four entries in `Criteria`.
- "One page lands in dead-letter because it writes money as $7.00, one page is held because its rows do not add up, and bad rows are quarantined with the rule that caught them." | internal/posdesk/gen.go:121 | The event log reads: Rail North p2 moved to dead-letter after 3 attempts, money "$7.00".

## Not run

- The Try it steps on the live address: the network refused it. They were run on a local build.
- The `git clone` line: the project was run from an existing checkout.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing.

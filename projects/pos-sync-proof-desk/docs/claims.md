# Claims

Checked against a local build and, for the Try it steps, the live address driven with Chromium.

- "**"Proven" is computed from the run, not typed in.**" | internal/posdesk/engine.go:323 | Synced and replayed the three groups: both cards turned to proven once two groups, an empty dead-letter lane, a clean replay and clean rows were reached. The ringside card reads "proven" with "1 held", which is the stated limit.
- "**A replay of the same page does not count a sale twice.**" | internal/posdesk/engine.go:195 | Brass Rail Group: 120 stored rows before and after the replay. Read the branch: a known id is skipped without comparing the row.
- "**A page that does not add up is held whole.**" | internal/posdesk/engine.go:173 | Rail Bar page 3: "rows sum to $197.00 but provider reports $211.50; whole page held back". Its rows are not in the store.
- "**A new source plugs into the same queue.**" | internal/posdesk/engine.go:90 | Pressed "Add invoice source" and synced: 33 invoice rows stored through the same queue. The digest listed no invoice venue, which is the stated limit.
- "It needs two customer groups, none of its own pages sitting in dead-letter, a replay started with none of its replayed pages storing a new row, and a fresh check of its stored rows." | internal/posdesk/engine.go:324 | Read the four criteria on the card and in the code.
- "This app runs messy exports through a queue and checks, and calls a connection "proven" only when it passes four live criteria." | internal/posdesk/engine.go:330 | `Proven` is the AND of the four entries in `Criteria`.
- "One page lands in dead-letter because it writes money as $7.00, one page is held because its rows do not add up, and bad rows are quarantined with the rule that caught them." | internal/posdesk/gen.go:121 | The event log reads: Rail North p2 moved to dead-letter after 3 attempts, money "$7.00".
- "Apart from planted faults, sales are dated December 2026, so in early 2028 the 400 day rule would start to reject them." | internal/posdesk/gen.go:47 | Read the base date, 1 December 2026, and the 400 day limit in checks.go; 400 days later is January 2028. Not run with a later clock.

## Not run

- The `git clone` line: the project was run from an existing checkout.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing.

# Claims

Checked against a local build driven with Chromium. The live address was not reachable from the network used.

- "**The desk says what would change the answer.**" | internal/advisor/score.go:136 | Testability and Reversibility at 5, the rest at 3: "If Member data containment were 0" and "If Time to first release were 0", the synchronous service wins. At the starting weights: "No single weight change alters the winner."
- "**Standards are data, and they are checked for each option.**" | internal/advisor/score.go:58 | Proposed the hosted engine with "y" as each reason: recorded as rejected, and two architect approvals did not change that. Proposed the event service with "x" as the reason: accepted as an exception, which is the stated limit.
- "**Acceptance follows fixed rules.**" | internal/advisor/store.go:186 | As author with other capitals: refused. The same reviewer twice counted once. Two engineers: "needs one approval from an architect". A change request blocked it, the architect's approval then gave "accepted".
- "**The record lists tests and rollout for the chosen option.**" | internal/advisor/score.go:157 | The event service record has the repeated-message test and "ADD contract tests". The audit-log line for options without it is in score.go:167.
- "The margin shrinks from 10 to 2.7 points, and the desk names two weights that would now change the winner." | internal/advisor/score.go:132 | Moved the two sliders: "Margin over second place: 2.7 points", two lines below it.
- "It is refused until you say why the third-ranked option wins, and why it may skip contract tests." | internal/advisor/store.go:74 | Two refusals in turn: "ranks #3 under these weights", then "record an exception with a reason".
- "Offers two scenarios, one with four options and one with three" | internal/advisor/data.go:60 | Counted the entries in `Scenarios`.
- "Six criteria, each with a weight from 0 to 5" | internal/advisor/data.go:41 | Counted the entries in `Criteria`, and six sliders.

## Not run

- The Try it steps on the live address: the network refused it. They were run on a local build.
- `tests/walk.py`: the Python Playwright package was not installed. The same path was walked with Playwright for Node.
- The `git clone` line: the project was run from an existing checkout.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing.

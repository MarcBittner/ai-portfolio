# Claims

- "**Readiness is worked out, not typed.**" | src/relnotes/rules.py:18 | live walk: moving HUB-107 changes HUB-109
- "It follows build days, sign-offs, blockers and needed items." | src/relnotes/rules.py:18 | read reasons()
- "The limit: a needed item left behind in an earlier release is not checked." | src/relnotes/api.py:62 | live walk
- "**The server refuses to publish a release that does not read Go.**" | src/relnotes/api.py:99 | pytest test_guided_path_ends_published_and_locked
- "The limit: there is no sign-in, so it does not check who publishes." | src/relnotes/api.py:94 | read api.py
- "**Notes come from the release's own items.**" | src/relnotes/rules.py:75 | live walk: moved items absent from 27.1 notes
- "A moved item drops out of the release it left." | src/relnotes/api.py:86 | live walk
- "The limit: published notes are a saved copy, so an item moved in later is missing from them." | src/relnotes/data.py:17 | read data.py
- "**A draft is checked by plain code.**" | src/relnotes/rules.py:94 | live walk: three problems
- "It looks for item numbers, and reports a line that starts with `-` or `*` and has none." | src/relnotes/rules.py:99 | read check_draft
- "The limit: other unnumbered text can pass, and the wording of a claim is not checked." | src/relnotes/rules.py:99 | read check_draft
- "Release 27.1 reads Hold, with 3 of 5 items not ready." | src/relnotes/data.py:23 | live walk
- "Builds four texts from the items in the release" | src/relnotes/rules.py:90 | live walk

## Not run

- All Try it steps were run on the live address.

## Pictures

- Pending.

## Unsure

- Nothing.

# Claims

- "Code ranks the roadmap, and the model writes about it." | src/stratadv/roadmap.py:35 | pressed the four weight buttons; the order changed with no model
- "The commitment top-up is not placed ahead of right-sizing and spot." | src/stratadv/roadmap.py:48 | test_rank_follows_weights_and_commit_waits; seen on all four presets
- "A drafted recommendation is checked before it is shown." | src/stratadv/llm.py:38 | test_invented_number_is_rejected
- "Each part needs a fact id from the list." | src/stratadv/llm.py:43 | the eval's corrupted drafts were rejected
- "A cause is named only when exactly one test holds." | src/stratadv/triage.py:105 | read investigate(); the eval passed 14 of 14
- "An identity fix needs the security rota." | src/stratadv/actions.py:57 | on the page: platform-oncall refused, security-oncall approved, both logged
- "Six pieces of work, ranked by three weights, with facts, risks and rollout." | src/stratadv/roadmap.py:14 | page listed six rows
- "Seven possible causes tested against the signals of a case, a proposed fix where one applies and an optional model opinion." | src/stratadv/triage.py:5 | page listed seven hypotheses
- "the thresholds are fixed, and the 14 cases were written beside them." | src/stratadv/triage.py:30 | eval listed 14 cases

- "The commitment buys up to 70% of steady on-demand, at a 28% discount." | src/stratadv/fleet.py:11 | read the constants; the page showed a buy of $35,429 saving $9,920


## Not run

- The live address: this session's network refuses it, so the steps were done in Chromium on a local copy.
- With a real model: none was available. Model replies were stubbed in tests.

## Pictures

- `main.webp` and `after.webp` are pending.

## Unsure

- That the live address serves this code.

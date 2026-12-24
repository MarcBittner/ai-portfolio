# Claims checked

- "Code gives the verdict." | src/fixgate/gate.py:114 | read review(): no model call; pytest passed with no gateway set
- "A blocked draft gets no pull request." | src/fixgate/api.py:30 | POST /api/review with the unguided TM-4 draft: no pr key; approve with a blocked draft refused
- "Limit: apart from the public member names, it does not check who receives a role, so an extra narrow grant to a stranger passes." | src/fixgate/gate.py:128 | added an objectCreator grant for an outside user to the guided TM-1 draft: ready for the owning team
- "The merge is refused under another team's name." | src/fixgate/pr.py:23 | live step 3: Product Security refused, owning team merged
- "A live model draft takes the same path." | src/fixgate/model.py:13 | live Ask a model now returned a draft that was blocked; pytest covers the no-gateway sample
- "Pick the TM-4 finding." | src/fixgate/findings.py:51 | live step 4 blocked with three problems

## Also seen

- A role given as a list returns HTTP 500. A workload identity condition of repository != '' passes.

## Not run

- The git clone line. The other commands ran on a copy with Python 3.13.

## Pictures

- Pending. docs/main.webp and docs/after.webp come from a script.

## Unsure

- Nothing kept that is unsure.

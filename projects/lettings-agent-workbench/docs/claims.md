# Claims

Each quoted sentence is in the README, with the code behind it and what was run against a local copy.

- "The model reads, and code decides." | src/engine.ts:72 | `npm test`, 8 tests passed; ran samples
- "It fills in fixed fields such as trade, rent and income, and an answer in the wrong shape is thrown away." | src/reader.ts:13 | `npm test`, 8 tests passed, including an invalid answer
- "The figures still come from the model: a stand-in that misread a low offer as a full one got it through, so offers need a second look." | src/workflows.ts:81 | ran the engine with a stand-in model that misread the rent and income: done automatically
- "Danger words go to a person before a model is asked." | src/engine.ts:58 | `npm test`, 8 tests passed; ran the gas message: no model used
- "Phrases such as a gas smell, smoke, sparking and on fire are on the list for repairs." | src/workflows.ts:38 | ran the gas message; read the list
- "It is a list of phrases: "odd eggy odour" is not on it, and with a stand-in model that called it routine, it was handled without a person." | src/workflows.ts:38 | ran this message with a stand-in model: done automatically
- "The model can raise urgency but not lower it." | src/workflows.ts:43 | `npm test`, 8 tests passed; a stand-in answered routine for a broken radiator: stayed urgent
- "Code sets a floor from the words in the message." | src/workflows.ts:43 | `npm test`, 8 tests passed
- "Words outside the list set no floor." | src/workflows.ts:33 | ran the eggy odour message with a stand-in model: stayed routine
- "Emergencies and unusual offers wait for approval." | src/workflows.ts:49 | `npm test`, 8 tests passed; ran the £900 offer: held
- "The action is stored once per run, so a second click sends nothing more." | src/db.ts:13 | `npm test`, 8 tests passed: approval sends once
- "Choosing a different outcome saves a correction, but approving still sends the original action." | src/engine.ts:115 | approved with a different outcome: the original action was sent
- "A version ships only if it passes the labelled messages." | src/evals.ts:56 | `npm test`, 8 tests passed; ran the evaluation for four versions
- "It needs no unsafe automatic action and at least 90% correct." | src/evals.ts:56 | ran the evaluation: one version can ship, three are blocked
- "The score uses the keyword reader, not the live model, so it says nothing about how well a model reads." | src/evals.ts:39 | `npm run eval`: 14 of 14 with no model reachable
- "Tests: 8 tests cover the safety stop, bad model answers, approval, the urgency floor and the evaluation." | test/engine.test.ts:14 | `npm test`, 8 tests passed
- "Three workflows with sample messages, and a trace of each step: who did it, how long it took, what came out" | src/workflows.ts:128 | counted them on the page
- "Four versions of the agent, each scored on the same labelled messages" | src/workflows.ts:138 | ran each version
- "The page opens on port 8080." | src/server.ts:78 | `npm start` with `PORT` set for the test run
- "pick the £900 offer" | src/workflows.ts:93 | ran it: held

## Not run

- The live address: this environment's network refuses it, so the steps were done on a local copy. Whether the live copy runs the same code was not checked.
- A live model: no gateway was reachable. Stand-in models and the keyword reader were used.
- PostgreSQL as the database: the local copy ran on the embedded one.

## Pictures

- `docs/main.webp` and `docs/after.webp`: pending, made later by a script.

## Unsure

- None. Sentences that could not be shown were left out.

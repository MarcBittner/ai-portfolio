# Claims checked for the README

- "The model adds to the text reader's rules." | src/scoper.ts:22 | read the append loop; local app, "Do not notify anyone, ever." gave one notify rule
- "A keyword reader in code makes rules first, and accepted model lines are added after them." | src/scoper.ts:37 | read scope(); no model service was run locally
- "Model lines are checked." | src/rules.ts:9 | npm run eval: scripted replies with an unknown action and a wrong argument were rejected
- "A threshold is compared with the request." | src/rules.ts:23 | parseLine with a $5,000 request: total>5 rejected; total>5000000 and total<5000 accepted; channel=webstore and country=ZZ accepted
- "Some gaps become questions." | src/parser.ts:58 | local app: "Hold wholesale orders." produced the minimum value question; other three read at src/parser.ts:59-61
- "Below it: the rules and where each came from, questions for the customer, the sample orders, a GraphQL query box, and a table that matches rules to four reusable modules where one fits" | src/library.ts:6 | local app: two rules matched, shipment and notify rules of the second sample did not
- "Sessions idle for 30 minutes are dropped on a later API call, the first one created is dropped when there are too many, and a restart clears them." | src/server.ts:20 | read tenant()
- "Eval: the parser scores an overall F1 of 0.917 on ten labelled requests, and the gate is 0.80." | src/eval.ts:6 | npm run eval printed overall F1 0.917 over 10 asks

## Not run

- The model path: no model service was available on this machine and the public demo is down.

## Pictures

Pending. There is no live address to take them from; they need a local run.

## Unsure

Nothing.

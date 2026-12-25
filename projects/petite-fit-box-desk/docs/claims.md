# Claims

- "The box is cleared to ship, though nothing is sent." | app/desk.tsx:212 | live page
- "A quote has to be in the note." | lib/llm.ts:34 | npm test
- "Rules read the note when the model cannot." | lib/llm.ts:47 | npm test; read the fallbacks
- "Rules add what the model missed." | lib/llm.ts:69 | live page: built-in rules added 1 it missed
- "A poor fit needs a written reason." | lib/fit.ts:109 | live page: Not sent; npm test
- "The send check uses the signals the browser sends, when there are any." | app/api/send/route.ts:10 | read the route
- "Three invented shoppers with sample notes" | lib/data.ts:33 | live page
- "Privacy: with the model on, the garment name, the note and the visitor's address go to the endpoint." | lib/llm.ts:53 | read the code
- "Tests: 12 tests, including a reading check on 20 labelled notes." | test/eval.test.ts:3 | npm test: 12 passed

## Not run

- No local run with a model, and `npm run dev` was not driven by a browser.

## Pictures

pending

## Unsure

- none

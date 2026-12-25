# Claims

- "The model picks from a short list." | src/model.ts:28 | npm test 11/11; live demo Ask the model
- "Code checks the pick." | src/model.ts:41 | read suggest()
- "Substitutes follow written rules." | src/plan.ts:15 | live demo: four Try anyway presses refused with reasons
- "The model is asked only when you press the button." | web/main.tsx:90 | read ask()
- "The sample queue reads 12 of 40 vehicles, with three parts short." | src/catalog.ts:89 | live demo
- "The count reaches 40 of 40." | src/plan.ts:66 | live demo after three approvals
- "Eval: 22 hand-labelled lines, including lines that must be left to a person." | src/eval.ts:5 | npm run eval: all pass

- "Data: making an approval also clears records older than a day." | src/service.ts:60 | read approve()

## Not run
- `npm start` and the Docker image: no PostgreSQL run here. Try it was done on the live demo. `npm ci`, `npm test`, `npm run eval`, `npm run build` were run.

## Pictures
pending

## Unsure
- none

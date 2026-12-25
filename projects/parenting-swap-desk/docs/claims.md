# Claims

- "The model picks dates and a reason, nothing else is used." | src/model.ts:30 | npm test (rejects a date the message never mentions); live draft said every date is in the message
- "Code writes the drafted note." | src/plan.ts:44 | live draft note matched noteFor
- "The server checks again." | src/app.ts:79 | npm test (send and accept flow); live blame phrase blocked
- "The screen says who read the message." | src/model.ts:67 | npm test (falls back when the model fails)

## Not run

- Container build.

## Pictures

Pending.

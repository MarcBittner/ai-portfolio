# Claims

- "Invoice lines use a fixed id, so writing them again changes nothing." | src/filing.ts perform(), billing upsert with $setOnInsert | npm test, "version 2 files exactly once" cases
- "Version 1 passes one case of six, version 2 passes six." | src/review.ts | npm test, "version 1 passes only the case it was written for" and the six version 2 cases

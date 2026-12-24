# Claims and where they are backed

- "The agent posts an accrual on its own only with proof and within the limit" | src/engine.ts:autonomous | npm test (first, third and always-ask cases)
- "It holds a vendor's accrual while a look-alike payee is unanswered" | src/engine.ts:lookalike | npm test (look-alike case)
- "A model's suggestion is kept only when the sentence supports it" | src/language.ts:check | npm test (instruction case, with a model that adds two extra settings)
- "The CFO note is built from the same rows as the budget table" | src/language.ts:commentary | npm test (CFO note case)

# Health center equity analytics

Ask a quality question about a community health center in plain English, such as "What share of diabetic patients have poor A1c control, by race and ethnicity?", and get back a table of rates by group, with confidence intervals and the groups that fall furthest behind flagged.

The language model does one narrow job: it turns the question into a small structured query. Everything after that is ordinary, tested TypeScript. The numbers are never written by the model, and a sentence it writes is thrown away if it contains a number the code did not compute.

All 2,400 patients are synthetic. Some gaps are built into the data on purpose (for example, uninsured and Spanish-speaking patients have worse blood pressure control) so the equity view has something to find.

## Try it (about 3 minutes)

1. Open the page and press **Run** on the first example. Read the parsed query, the summary, and the table. Red bars are groups at least 5 points worse than overall.
2. Pick **Example 2**, a loosely worded question the rule parser cannot read. The model reads it, the validator checks the result, and the page says which one answered and whether the rule parser agrees.
3. Pick **Example 4**, a request about one named patient. It is refused before anything runs.
4. Scroll to the eval table: rule-parser accuracy per question class, with a gate on the classes where a mistake means a wrong number or a privacy leak.

If the shared small model is busy or unreachable, the page says so and falls back to the rule parser. It never shows a model answer that did not pass the checks.

## Why it is built this way

Health centers report the same few measures every year and are asked to look at them by race, language and insurance. Most of the work is not the model; it is getting definitions, small groups and privacy right. So the model is kept at the edge, where a mistake is caught by a validator, and the arithmetic is plain code that can be tested.

## Technical details

- **Stack:** TypeScript on Node 20 with no runtime dependencies. One server file, a single static page with hand-drawn bars, one container (192 MB).
- **Measures** (`src/measures.ts`): diabetes HbA1c poor control, blood pressure control, cervical and colorectal cancer screening, each with an eligibility rule in the style of the federal health-center reporting measures. Rates carry Wilson 95% intervals. Groups under 11 patients are suppressed (no rate, no counts). A group is flagged when it is at least 5 points worse than overall, in the direction that is worse for that measure, with n of at least 30.
- **Query spec** (`src/query.ts`): `{measure, by, filters}` from a fixed vocabulary. `validate` rejects unknown measures, groupings, filter values, and grouping and filtering on the same field.
- **Parsing** (`src/pipeline.ts`): a privacy guard runs first and refuses identifiers, dates of birth, named patients and patient lists. The model (through the shared gateway, `LLM_GATEWAY_URL`) proposes a spec; if the validator rejects it, the rule parser's reading is used and the page says why. When the gateway answers from a fallback or offline tier the page shows that label.
- **Summary check:** every number in the model's sentence must be one the code computed (rate, n, count, gap or interval bound); otherwise a template sentence is shown.
- **Eval** (`src/evalset.ts`, `npm run eval`): 24 labelled questions in five classes, scored on the rule parser alone with no network. The paraphrase class (2 of 4 today) has no floor because that is the model's job; the other classes gate at 100%.
- **Tests:** `npm test` (14 tests: counts against a hand count, suppression, flag direction, validator, privacy refusals, a stub gateway returning valid, invalid and junk output, HTTP routes).
- **Run:** `npm ci && npm test && PORT=8080 npm start`; set `LLM_GATEWAY_URL` to enable the model. Deploy contract: `Dockerfile`, `$PORT`, `GET /health`, `oracle.conf`.

# spec-sheet-extraction-eval-lab

Turns messy product spec sheets and safety data sheets into structured fields, and shows how you would know the extraction is any good.

Distributors of lab and industrial products hold millions of SKUs, each with a PDF that says things like "Store between two and eight degrees Celsius" or "Max. working pressure 120 psi". Asking a model about every sheet is slow, costly and inconsistent. This demo does it in layers:

- **Rules read what rules can read.** CAS numbers (checksum-validated, so a part number that looks like one is ignored), purity, hazard codes, storage temperature, container volume, working pressure and wetted material, with units converted to one form. Every value points at the exact words it came from.
- **The model only sees leftovers.** If a sheet mentions a field but the rules found no value, one short call asks for just those fields. A model answer is kept only if its quote is really in the sheet and every number in its answer appears in that quote. A made-up or converted number is rejected on screen.
- **Everything is measured.** 20 hand-labelled sheets, per-field precision and recall, and a pull-request gate: a change that improves the average but lowers precision on one field is blocked.
- **Records from two feeds are matched.** The same chemical arrives from two distributors under different names; CAS number and pack size merge them, weak evidence goes to a review queue.

## Try it (about three minutes)

1. **Extract tab.** The page opens on a trypsin sheet. Press *Run rules only*: green highlights show what the rules found and where. Storage temperature is missing because the sheet says it in words.
2. Press *+ model for leftovers*. Only the missing field is sent. The page names the model tier that answered (often a small CPU model on the shared free path) and shows each answer with its quote and a kept or rejected verdict.
3. Press *Simulate a wrong model answer*. An invented "99 bar" is injected and is rejected because its quote is not in the sheet.
4. Switch the sheet to *Ethanol absolute (US gallon, Fahrenheit)* and compare rules *v1* with *v2*: v2 converts gallons and degrees Fahrenheit.
5. **Eval and PR gate tab.** *PR: add unit conversion and ranges* passes. *PR: loosen the rules* barely changes the overall precision but fails on CAS and purity, so it is blocked. Scroll to see how many model calls the routing saves against one call per sheet.
6. **Match across feeds tab.** Seven merges, three review items, one record with no match; a no-CAS record is never merged automatically.

## Run it

```bash
npm ci
npm test                 # compiles, then node --test
npm run eval             # per-field scores and the gate on v2
npm run build && PORT=8080 LLM_GATEWAY_URL=<gateway> npm start
```

## Technical details

- **Stack:** TypeScript on Node 20, no runtime dependencies (`node:http`, `fetch`), a single static page. One container, 192 MB, `GET /health`, listens on `$PORT`. State is in memory; there is no Postgres or BigQuery here, only the data shapes a catalog pipeline would load into them.
- **Extractor** (`src/extract.ts`): three rule versions behind one entry point. `v1` baseline, `v2` adds comma decimals, "4 x 2.5 L", gallons, fluid ounces, microlitres, psi/MPa/kPa, Fahrenheit, "between X and Y", "below X", and a material lexicon, `v3` is a deliberately loosened change (no CAS checksum, a bare percent counts as purity). Values are normalised (mL, bar, °C as `low/high`, hazard codes sorted).
- **Routing** (`leftovers`): a field is a leftover when its cue word is in the sheet and no rule produced a value. One batched call per sheet at most.
- **Verification** (`src/verify.ts`): the quote must occur in the sheet (whitespace and case folded); numeric values must use only numbers present in the quote, including number words ("two", "sixteen"); text values must appear in the quote. A converted number therefore goes to review rather than being trusted.
- **Model path** (`src/llm.ts`): shared gateway, OpenAI-compatible, `LLM_GATEWAY_URL`. The tier and label are shown in the page. If the gateway is busy, over the visitor limit or only has canned text, the rules result stands and the page says why. The guided requests are in the gateway's pre-warm list so they answer from cache.
- **Eval** (`src/evalrun.ts`, `src/docs.ts`): 20 synthetic sheets (11 reagent, 9 equipment) with hand labels; a value counts only if it equals the label exactly. Rules only, so results are identical on every run. Gate: no field's precision may drop by more than 0.02, overall F1 may not drop, overall precision stays at 0.95. `npm run eval` exits non-zero on failure and runs in CI.
- **Matching** (`src/resolve.ts`): block on CAS (or a shared name word when CAS is missing), weighted score over CAS 0.5, pack size 0.25, purity 0.1, name overlap 0.15, redistributed over the fields present; at 0.80 or above merge, 0.50 to 0.80 review; without a valid CAS on both sides the score is capped at review.
- **Limits:** synthetic sheets as plain text (no PDF or table parsing), 20 labelled sheets, English only, fixed list of seven fields and six materials. The numbers describe this small set, not catalog-scale accuracy.

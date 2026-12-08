# auction-listing-ingest-agent

Vehicle listings arrive from outside partners: auction houses, dealers and venues. Each partner sends a different file shape, and each one changes it without warning. When that happens the import silently breaks and someone has to read the new file and fix the mapping by hand.

This demo shows an agent that does that job for a human to approve. Three synthetic feeds flow into one merged catalog. You break a feed on purpose, the pipeline stops publishing it, the agent proposes a new mapping, code checks the proposal, and you approve it.

**Live:** https://auction-listing-ingest-agent.demo.tanglement.ai

## Try it (about three minutes)

1. Open the page. Three feeds are healthy and the catalog already holds 14 merged vehicles.
2. Under **Try this**, pick *Dealer B renames columns and quietly switches to kilometres* and press **Receive feed**. The feed is halted, the last good data stays published, and the page names the missing fields.
3. Press **Propose a fix**. The table shows each changed field, where it now comes from, and the evidence. The odometer fix is marked *cross-feed*: the same cars are listed in other feeds, and only the kilometre conversion makes the numbers agree.
4. Press **Approve and re-ingest**. The catalog is rebuilt and the audit log records the new mapping version.
5. Reset, then try *Venue C sends only new lots with two unlabelled price columns*. No other feed lists these cars, so code cannot tell the reserve from the sale price. Here the model is asked, its tier is shown, and the proposal is marked *needs review*.
6. Try *Dealer B stops sending a price*. The agent abstains. It does not invent a field.
7. Open the **Eval** tab: every drift class is applied to every feed with a known right answer, and the count of confident wrong fixes must stay at zero.

## Why it is built this way

- **Code decides, the model suggests.** Field names, value shapes and cross-feed agreement settle almost every case. The model is only asked about what code could not resolve, and its answer is accepted only if the values fit the target field. A wrong guess about a price column can still look plausible, so any model-proposed field is flagged for a human.
- **A broken feed never publishes.** If more than a quarter of records fail validation, the feed is halted and the previous good data stays live.
- **Nothing is applied without approval.** A proposal is shown, approved or rejected, then logged. An abstained proposal cannot be applied.
- **Honest labels.** The page shows which model tier answered, and says so when the model was not needed or failed.

## Run it

```
npm ci
npm test        # builds, then runs the node test runner
npm run eval    # per-class table and the regression gate
PORT=8080 LLM_GATEWAY_URL=<gateway> npm start
```

Without `LLM_GATEWAY_URL` the app runs fully offline and simply never asks the model.

## Technical details

- **Stack:** TypeScript (strict) on Node 20, the built-in `http` server and test runner, no runtime dependencies. Static single-page UI.
- **Canonical model:** `lot_id, chassis_id, title | year/make/model/trim, price, mileage, location, url`. A mapping is `canonical field -> { source path, transform }`; transforms are a closed set (`identity`, `km_to_mi`, `gbp_to_usd`, `eur_to_usd`), so a model cannot invent one. Dotted paths reach nested objects.
- **Ingest:** `src/feed.ts` parses JSON or semicolon CSV; `src/canon.ts` applies a mapping, validates ranges, normalises makes, splits titles and merges duplicates (chassis match, otherwise same year/make/model with mileage within 3% and price within 20%).
- **Drift detection:** a feed is halted when more than 25% of records fail, or none parse. The report lists mapped paths that vanished and fields nobody maps.
- **Healer (`src/heal.ts`):** keeps mappings whose source still exists and fits; scores the rest by name tokens plus value shape, accepting only unambiguous matches; resolves leftover numeric columns by replaying them against cars that other feeds also list (`cross-feed` evidence), which also catches a silent unit or currency change under an unchanged column name; asks the model for what remains; finally replays the full mapping over the received records and abstains if under 90% pass.
- **Model path:** `POST {LLM_GATEWAY_URL}/v1/chat/completions` with `max_tokens` 60 and a one-line-per-field answer format. Lines naming unknown or already-used fields, closed targets or values that do not fit are rejected and listed. The reply tier and label are returned to the UI.
- **State:** in memory, one pipeline per browser session, evicted after 30 minutes idle. Nothing is stored.
- **Eval (`src/eval.ts`):** 8 drift classes x 3 feeds plus one ambiguous case, with the right mapping built alongside each mutation. Reproduces exactly offline. The gate in `eval-baseline.json` requires zero wrong fixes and no regression in the pass count. Limits: the mutations and the healer were written together, so this measures regression and safety, not coverage of real partner formats; and the model path is exercised by unit tests with a fake model, not by the offline eval.
- **Deploy:** `Dockerfile` (multi-stage, non-root, `$PORT`, `GET /health`), 192 MB (`oracle.conf`), read-only root filesystem.

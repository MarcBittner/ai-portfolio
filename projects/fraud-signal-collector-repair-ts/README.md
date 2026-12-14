# fraud-signal-collector-repair-ts

**Live:** https://fraud-signal-collector-repair-ts.demo.tanglement.ai

A fraud-detection pipeline starts with collectors: code that reads ads, look-alike shops, marketplace listings and official price feeds. Sources break constantly. The loud break is a collector that returns nothing. The quiet break is worse: the page still loads, rows still come back, and the numbers are wrong.

This is a small TypeScript and Node service that collects from four such sources and looks after its own extractors. A batch that fails its contract is held whole, with the raw page saved. An agent proposes a repaired extractor, the same contract judges it, a person approves it, and the held pages are replayed so nothing is lost and nothing wrong is stored.

## Try it (about three minutes)

1. Open the live page. Four sources are healthy and have stored signals.
2. On **Official brand price API**, press **Change source**, then **Collect**. The feed still returns four rows, but prices are now in cents. The contract holds the batch because the median price moved 100 times.
3. Press **Investigate**. The agent compares the new values with the last good batch and proposes a scale factor of 0.01. Press **Approve repair** and the held page is replayed: signals go from 4 to 8, all in dollars.
4. Repeat on **Ad library pages**, **Cloned brand shops** and **Counterfeit marketplace listings**. Each redesign breaks the old selectors in a different way (hashed class names and a decoy label, a table turned into a grid with a currency prefix, a seller name moved into a data attribute). The proposed selectors are shown before you approve.
5. Read the audit log at the bottom. Every step is recorded and hash chained.

## Why it is built this way

- Nothing unchecked is stored. A collector that passes no contract does not write to `signals`.
- The model never decides alone. It proposes selectors, and the contract plus a person decide. If the model's reply is unusable or fails the contract, a rule-based search matches last good values to elements on the new page, and the screen says which of the two produced the repair.
- Replaying held pages is what makes a repair worth approving: the data lost overnight comes back.

## Technical details

- TypeScript on Node 22 (type stripping, no build step for the server), Postgres through PGlite (tables `source_state`, `signals`, `audit_log`, per-session rows), React 18 bundled with esbuild.
- `src/html.ts` is a small HTML parser and selector engine. `src/extract.ts` runs an extractor spec (row selector, field selectors, optional attribute and scale) over HTML or JSON. `src/contract.ts` holds the checks: minimum rows, non-empty fields, URL shape, plausible price, and median drift against the last good batch. `src/repair.ts` has the model call (via the shared gateway, labelled with the tier that answered) and the rule-based induction.
- The page layouts are generated in process, so the demo scrapes no real site and needs no browser. The extractor interface takes a page string, so a Playwright-rendered page can be passed in unchanged.
- Tests: `npm test` (node:test) covers the parser, the contract, repair of every source and the HTTP guided path. `npm run typecheck` runs tsc.

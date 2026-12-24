# Claims: consolidation-lineage-desk

Run on a local copy with PostgreSQL 16: 10 Python tests and 2 Vitest tests passed. The page was walked in Chromium.

- "A miscalculated update does not reach the report." | src/conslineage/ledger.py:124 | Draft update: "Rejected. The report was not changed.", three totals named, and the test compares the report before and after. A waiting change set to 9,999,999 was published, so the README names that limit
- "The quick update is tested against a slow one." | src/conslineage/ledger.py:49 | Added $1 to a stored total by hand: the sync was rejected and named it. A euro rate of 9 set before the first rebuild was published, so the README names that limit
- "An amount equals the lines behind it." | src/conslineage/ledger.py:14 | "6 transactions add up to 21,882.35. The report shows 21,882.35." The test does this for the amounts in the four views
- "Gross and operating profit are sums of such amounts and cannot be opened." | web/src/App.tsx:92 | Read and seen: those rows have no button
- "A change to a signed-off month's total is refused." | src/conslineage/ledger.py:85 | Amended an October amount by $1: rejected with "Oct moved by $1.00". Moved an October cost from Software to Marketing: published, so the README names that limit
- "It is published, and six changed amounts are highlighted." | web/src/App.tsx:91 | Counted six highlighted cells in November
- "Of six syncs sent together, one was published and the others were told that the changes are already in." | src/conslineage/ledger.py:102 | Six parallel `curl` calls: one 200 and five 409

## Not run

- The live address: this network refuses it. The Try it steps were done on a local copy.
- The Docker image: no Docker daemon here. The printed commands were run against a local PostgreSQL instead.

## Pictures

Pending. `docs/main.webp` and `docs/after.webp` are linked and are taken later by a script.

## Unsure

Nothing left. Sentences that could not be shown were deleted.

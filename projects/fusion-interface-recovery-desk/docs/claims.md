# Claims in the README and what was run

The live address was out of reach of the network used here, so "local" means the app built from this folder and driven in Chromium.

- "One bad record does not stop the file. Each record is checked alone and held with a reason, while the rest post. The limit: a record shows its first problem only, so a second one appears after the first is fixed." | src/engine.ts:68 | local: run vouchers, 6 posted and 4 held, each with a reason. check() returns the first problem it meets
- "A file sent twice is posted once. Each record's key is the file id plus its own number, and a known key is skipped. The limit: the same vouchers under a new file id count as new and post again." | src/engine.ts:54 | local: second run says 10 skipped. Broken on purpose: the same XML with a new fileId posted 6 and held 4 again, which is the stated limit
- "An outage leaves nothing half done. The run stops before the first record is loaded, so a retry starts clean. The limit: the outage is simulated on the first grants run, and a failure partway through a file is not modelled." | src/engine.ts:48 | local: first grants run says 503 and posted stays empty; retry posts 8. Test "an endpoint outage posts nothing and the retry posts once"
- "Totals are checked before and after. A file whose count or amount differs from its own control totals is refused. After a run, received must equal posted plus held. The limit: two wrong amounts that cancel out pass." | src/engine.ts:44 | one amount changed, or one voucher removed: "Control totals do not match the file. Nothing was loaded." Two amounts changed by +1 and -1 passed, which is the stated limit
- "A correction meets the same checks. A payee outside the supplier list or a date in a closed period is refused. The limit: the date test looks at the format and the first open day, so an impossible date such as month 13 gets through." | src/engine.ts:109 | POST /api/fix with 2026-11-30 and with an unknown payee: both 409. With 2026-13-45: 200, which is the stated limit
- "The queue is empty and all 10 vouchers are posted." | src/engine.ts:89 | local: "No held records." and Posted 10 for $11,305.34
- "The same file comes in a second time, and all 10 records are skipped as already received." | src/engine.ts:58 | local: "0 posted, 0 held, 10 skipped as already received"
- "`node:test`, 7 tests" | test/engine.test.ts:9 | npm test: tests 7, pass 7
- "Money: amounts are added in whole cents, which avoids rounding drift in the totals." | src/engine.ts:142 | read: cents() rounds each amount to an integer before sum()

## Not run

- The live address. The five steps were walked locally instead.
- The Dockerfile: no Docker daemon here.

## Pictures

- Pending: `docs/main.webp` and `docs/after.webp` are linked and are added later by a script.

## Unsure

- No sentence is left open.

# Claims in the README

- "On **Overdue supervisor course** the verdict is "Do not show this yet": 3 of 10 named people come out wrong." | web/tests/proof.test.ts:23 | npm test, and the page in Chromium
- "Four edits make the 11 named people come out right." | web/tests/proof.test.ts:37 | npm test, and pressed Find a fix in Chromium
- "It makes 154 calls where 7 were needed, and one card stays on hold for 23 days." | web/tests/proof.test.ts:100 | npm test, and the page in Chromium
- "The limit: it knows seven kinds of edit, puts at most five together, and stops at 3,000 queries." | web/src/engine/repair.ts:68 | counted in `candidates`: exists, not exists, blank counts, fallback date, edge, same rule for related people, exception

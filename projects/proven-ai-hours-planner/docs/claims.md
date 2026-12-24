# Claims in the README and what backs them

- "850 claimed hours shrink to 179 that hold up, step by step" | web/src/store.test.ts:15 | vitest: totals of the sample are 850, 179, 120 and 238
- "Broker email replies claims 240 hours." | web/src/sample.ts:18 | the largest claim in the sample, opened in the running container
- "The plan uses 16 of your hours and expects 67 back every four weeks." | web/src/store.test.ts:23 | vitest, and read from the page in the running container
- "The plan changes to 133 hours back, and other work moves to **Not now**." | web/src/store.test.ts:24 | vitest: finishing the review adds 66 to 67; read from the page

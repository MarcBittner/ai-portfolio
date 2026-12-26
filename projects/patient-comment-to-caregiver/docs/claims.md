# Claims and what backs them

- "One comment has 7 parts." | test/check.test.ts:195 | npm test, "routes the first sample comment as a careful reader would"; counted by hand on the page
- "the thanks are there, with 10 points" | test/api.test.ts:65 | npm test, "sends a held thank-you to the person chosen, once"
- ""Wrong pills" goes to safety review even when the answer says thanks." | server/check.ts:94 | npm test, "sends a wrong pill to safety review even when the answer calls it thanks"
- "A sentence no rule knows waits for a person." | server/check.ts:104 | npm test, "what no rule knows"
- "A unique key in MySQL stops a repeated request, also when ten copies arrive together." | server/schema.ts:33 | npm test, "holds when ten copies arrive at the same moment"
- "the points stay at 10 for the stay" | server/store.ts:169 | npm test, "gives points once a stay, however many thanks one patient writes"

# Claims and where they are proved

- "How many offers went out, how many led to a sale, and the last 20 steps" | src/server/desk.ts:53 | `npm test`, "the client buys the held piece" checks the two counts; the limit was read in the query
- "A test sends the same text twice at once, ten times." | tests/desk.test.ts:130 | `npm test`, "two associates pressing Send in the same moment"
- "**Quiet days:** seven days between texts protect clients who did not ask." | src/server/turns.ts:25 | `npm test`, "quiet days protect people who did not ask"
- "There are 24 desks." | src/server/desks.ts:12 | 200 different visitors, 10 at a time, 12 rounds, against the image with 256 MB: no error and no restart; the takeover is in `npm test`, "each visitor has a desk of their own"
- "A desk holds at most 40 clients." | src/server/desk.ts:181 | clients added until refused, against the running image
- "All desks together ask at most 60 times an hour." | src/server/desk.ts:29 | `npm test`, "the hourly limit for AI texts is shared by all desks"
- "**A text is compared with the store's facts before it goes out.**" | src/server/desk.ts:80 | `npm test`, "a text sent from an old page is refused" and the table in tests/wording.test.ts; unusual words such as "a third cheaper" get through, and the README says so
- "**The model only writes the words.**" | src/server/wording.ts:110 | the prompt was read at a stand-in model: first name, piece, price, store, day, and whether the client asked

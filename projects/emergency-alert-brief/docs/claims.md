# Claims in the README and what was run

The live address was out of reach of the network used here, so "local" means the app built from this folder and driven in Chromium. The model was a stand-in server that returned replies chosen to pass or to break the checks.

- "An AI fact must quote the message. If the quoted words are not in the message, the fact is dropped. The limit: this does not prove the words support the fact. In a test, the quote `old bridge` passed as evidence of a fire." | src/extract.ts:91 | stand-in reply with "he is bleeding": stopped, "the quoted words are not in the message". Broken on purpose: type fire with the quote old bridge passed, the stated limit
- "A denied fact is stopped. With `no fire` in the message, a fact that says fire is dropped with the reason. The limit: code looks at the three words before the quote, so a denial phrased at more length gets through." | src/extract.ts:92 | stand-in reply fire on "no fire": stopped, "the message says the opposite". Broken on purpose: "there is not one bit of visible fire here" passed as fire, the stated limit
- "AI facts do not change the card. They are listed below it. Who to send, what to ask and the urgency come from device data and text rules. The limit: the call-taker has to act on an AI fact by hand." | src/server.ts:67 | local: after the AI read type crash for the creek text, the card still said unknown, "not decided" and What happened?
- "Alerts join when place, time and type fit. They must be within 3 minutes and 75 to 300 meters, depending on accuracy. A fire and a chest pain call in one building stay apart. The limit: two separate crashes 50 meters apart would be joined." | src/brief.ts:82 | local: fire and chest pain at 88 Alder St are two cards. buildIncidents on made-up alerts: 4 minutes later or 1 km away stays apart, a second crash 50 m away was joined, the stated limit. 180 seconds is 3 minutes
- "It works without a model. The queue and the cards use no AI. The limit: text the rules do not know, such as the car in the creek, stays unread." | src/server.ts:70 | local without LLM_GATEWAY_URL: "The model did not answer (no model is configured)", queue and cards unchanged
- "The top line says 11 alerts became 7 incidents, and the first card is a crash at Ferry Rd at 4th Ave, built from 3 alerts." | web/app.ts:62 | local: read on the page
- "Measured effect: on the 11 sample alerts, joining and reading cut the cards from 11 to 7 and the open questions from 35 to 11." | src/eval.ts:24 | npm run eval: Raw feed 11 cards, 35 questions; Read and merge 7 cards, 11 questions
- "It found 20 of 21 labelled facts, with no wrong fact and no wrong join." | src/eval.ts:45 | npm run eval: factsFound 20, factsTotal 21, wrongFacts 0, wronglyMerged 0
- "`node:test`, 8 tests, and a replay of labelled alerts" | tests/brief.test.ts:15 | npm test: tests 8, pass 8
- "Limits: up to 10 added texts of 300 characters each." | src/server.ts:33 | read: slice(0, 10) and slice(0, 300)

## Not run

- The live address, and so a real model. The steps were walked locally with a stand-in model and once with none.
- The Dockerfile: no Docker daemon here.

## Pictures

- Pending: `docs/main.webp` and `docs/after.webp` are linked and are added later by a script.

## Unsure

- The old README named no live address. The one used here is in `catalog.json` and `scripts/live-urls.json`.

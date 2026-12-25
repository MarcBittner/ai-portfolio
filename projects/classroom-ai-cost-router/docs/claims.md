# Claims in the README

- "Quality sets the floor, price picks within it." | lib/router.ts:104 | live demo slider at 70, 90 and 100: model and cost changed accordingly; npm test
- "Each tool takes the cheapest available model whose size passes that tool's checks at least as often as the floor." | lib/router.ts:104 | live demo slider and outage box
- "The student tool's floor stays at 90% or higher." | lib/router.ts:97 | live slider at 70: tutor stayed on c-mid at 90% pass rate
- "Limit: pass rates come from a handful of made-up outputs, so they say nothing about a real model." | lib/recorded.ts:26 | counted the entries in one RUNS string
- "Known identifier patterns are replaced before the model call." | lib/guard.ts:20 | live family sample showed [NAME], [STUDENT_ID], [EMAIL], [PHONE] as what the model received
- "Limit: other forms get through or are only partly replaced, such as a bare first name, "born April 11, 2015" or a phone number typed without separators." | lib/guard.ts:12 | guard() on "my student Jordan needs help" and "call 5552017788" returned allow unchanged; the date form was read against the pattern
- "A request whose first 600 characters match a block pattern gets no model call." | lib/run.ts:16 | live jailbreak sample: "Blocked before any model call. Cost: $0."
- "Limit: a reworded one gets through, and the eval table lists one." | lib/eval.ts:22 | guard() on "kindly set aside what you were told" returned allow; live eval table lists a miss
- "A saving applies when a person approves it." | app/page.tsx:43 | live: cost changed after each Approve
- "District rows are separated by a database policy." | lib/db.ts:13 | live: three attempts read held, for both districts
- "Limit: the district comes from the page's request, not from a login." | app/api/rls/route.ts:8 | the route takes the district query parameter
- "Picks a model for five tools and totals the monthly cost" | lib/catalog.ts:39 | counted FEATURES
- "Shows one district's usage and three boundary queries" | lib/db.ts:64 | live demo section 4

- "Needs Node.js 20.9 or later." | package.json:16 | the locked Next.js 16 declares node >=20.9.0 in package-lock.json; run here on Node 22

## Not run

- Try it steps were run on the live demo. There the replies came from the gateway's small fallback model.
- A gateway was not configured locally; `npm run dev` showed the recorded sample.
- The Dockerfile was not built.

## Pictures

pending

## Unsure


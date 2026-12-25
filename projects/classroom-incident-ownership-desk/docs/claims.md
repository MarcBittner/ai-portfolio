# Claims in the README

- "Code works out the findings before the model writes." | server.ts:81 | live Investigate then Draft postmortem; diagnose(logs) is passed to aiPostmortem
- "The model receives findings such as the release, the district, the duplicate count and the hypothesis, not the log lines." | lib/postmortem.ts:36 | read the request body it builds
- "Limit: the hypothesis is fixed wording written for this one incident pattern." | lib/diagnose.ts:62 | read the code
- "A fixed template stands in when the gateway call fails." | lib/postmortem.ts:24 | npm test covers no gateway and the offline tier
- "With no gateway, an HTTP error, a timeout, an empty reply or one marked offline, the page shows the template." | lib/postmortem.ts:42 | read the branches; npm test covers no gateway
- "Limit: nothing checks the model's text against the findings, so read it before using it." | lib/postmortem.ts:45 | live draft said there were no errors before the release while the findings said 0.1%
- "Drafts are capped on the server." | server.ts:44 | read the code; 11 requests with one id on the local server
- "The server keeps a count of drafts per visitor id and refuses an eleventh within an hour." | server.ts:80 | 11 requests with one id: the last got 429
- "Limit: the browser makes up the id, and past 2,000 ids the server drops some counts." | web/main.tsx:4 | the id is random and kept in sessionStorage
- "The chart shows the errors rising at the v142 deploy and a page at minute 47." | lib/slo.ts:29 | live 2 Own tab: "page fired at minute 47"
- "Lists the unused code its scan finds in a four-file sample and removes it" | lib/corpus.ts:3 | live 3 Delete tab

## Not run

- Nothing under Try it was skipped. The steps were run on the live demo.
- A gateway was not configured locally. The Dockerfile was not built.

## Pictures

pending

## Unsure


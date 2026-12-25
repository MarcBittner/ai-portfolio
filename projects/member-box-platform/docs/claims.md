# Claims

- "One release check covers three storefronts." | src/pages/index.tsx:41 | released Plum on the live demo: all three cards showed kit v2
- "The accent color must reach 4.5 to 1 against white text." | src/kit/contrast.ts:17 | Blush blocked at 2.32 on the live demo
- "Limit: the check runs in the page and covers the accent color only." | src/pages/index.tsx:41 | read release()
- "The gateway assigns the experiment group." | gateway/kong/plugins/member-experiment/handler.lua:9 | npm test, plugin split test
- "Limit: the caller still sends the id, so choosing an id chooses a group." | gateway/kong/plugins/member-experiment/handler.lua:4 | read the handler
- "A lift does not ship if it slows the page too much." | src/lib/experiment.ts:40 | cache off on the live demo: Hold B, 251 ms added
- "Limits and cleaning sit in the gateway." | gateway/kong.yml:1 | skip pressed 8 times: five 200, three 429
- "A phone number written as (415) 555-0142 passes." | gateway/kong/plugins/prompt-guard/handler.lua:9 | sent it on the live demo: 0 removed
- "Sends 400 invented members through the gateway" | src/pages/api/traffic.ts:5 | live run: 186 plus 214 members
- "Allows 5 skip requests per clock minute for each member id" | gateway/kong.yml:38 | live run
- "Five requests are accepted and three are refused with 429, unless the presses run into a new clock minute." | gateway/kong.yml:35 | pressed on the live demo: five 200, three 429
- "refuses one over 600 bytes" | gateway/kong.yml:45 | read the plugin config and handler
- "The reset address only answers calls from inside the container." | gateway/kong.yml:57 | read the ip-restriction entry

## Not run

- Run it: the Docker image was not built here. `npm ci`, `npm run typecheck`, `npm test` and `npm run build` were run on a copy.
- Try it: all five steps were done on the live address with a headless browser.

## Pictures

Pending.

## Unsure

Nothing.

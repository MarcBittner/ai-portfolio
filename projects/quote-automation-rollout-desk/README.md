# Quote Automation Rollout Desk

Someone rolling out quote automation at a parts distributor has to show which quotes are safe to
send with no buyer, and answer an executive who wants to skip a check. This app replays past quote
requests against the rules and shows both. All companies, parts and prices are made up.

**Live demo: [quote-automation-rollout-desk.demo.tanglement.ai](https://quote-automation-rollout-desk.demo.tanglement.ai)**

## What a visitor can do
- See where a request waits, from SQL over 240 past lines.
- Set the rules and see coverage, wrong quotes and the go-live gate change.
- Test an executive's shortcut and get a yes or a no with its numbers.
- Query the data in Postgres running in the browser (PGlite); changes are rolled back.
- Copy the go-live note, with the open items for the next engineer.

## Stack
TypeScript, React, Postgres (PGlite). A small Python server serves the built files.

## Run
```
npm ci && npm run typecheck && npm test && npm run build
docker build -t quote-desk . && docker run -p 8080:8080 quote-desk
```

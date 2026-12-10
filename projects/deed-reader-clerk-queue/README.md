# Deed reader with a clerk queue

When a property changes hands, a tax assessor's office has to move the new owner onto the tax roll, usually by retyping the deed. This demo reads the deed, scores how sure it is about each field, and sends only the unclear ones to a clerk.

**Live:** https://deed-reader-clerk-queue.demo.tanglement.ai · all names, parcels and deeds are made up.

![The review screen](docs/screenshot.png)

## Try this (about three minutes)

1. **A clean warranty deed.** Press *Read the deed*. Every field passes, so press *Approve* and watch the owner change on the tax roll.
2. **A smudged scan.** The parcel number was read with letters in it. Press *Use 14-032-019*, then *Approve*.
3. **The seller is not the owner on record.** The roll shows someone else. Press *Return to filer*.
4. **Only half the property changes hands.** Approving keeps the current owner on the roll beside the new one.
5. **A trustee sells, with no price stated.** Approval is refused until the clerk ticks each unclear field.
6. Press **Read with AI too** on any deed to have a model read it as well.

## Why it is built this way

- A wrong owner on the roll sends a tax bill to the wrong person, so the system is allowed to say "not sure" and nothing is written without approval.
- The model is a second reader, never the authority. A value it proposes that is not written in the deed is thrown away.
- The confidence score comes from checks anyone can read: do the two readers agree, is the parcel on the roll, does the seller match the owner on record. The clerk sees the reason beside each score.
- The clerk's time goes where the doubt is: clean deeds take one click.

## Run it locally

```bash
cd projects/deed-reader-clerk-queue
npm ci
npm test
npm run build && npm start      # http://localhost:8080
```

## Technical details

- TypeScript throughout: a Fastify API (OpenAPI page at `/docs`) and a React front end bundled with esbuild.
- `src/rules.ts` is the pattern reader, `src/check.ts` does the scoring and roll checks, `src/store.ts` holds the queue and the approval rules.
- The model is reached through the shared gateway named by `LLM_GATEWAY_URL`. Without it, or when it is busy, the rules read alone and the page says so.
- State is in memory and resets on restart. A production version would keep deeds, readings and decisions in a database and take scanned pages through OCR first; this demo starts from text.
- Tests cover the five samples, the discard of invented model values and the approval gate.

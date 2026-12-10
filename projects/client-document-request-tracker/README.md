# Client Request Tracker

An accounting firm asks a client for eight documents before a year-end review. This app files what arrives against the list, says what is wrong with it, and writes one reminder for everything still open.

**Live demo:** https://client-document-request-tracker.demo.tanglement.ai (all names and figures are made up; no email is sent)

![The tracker after the client's second round of uploads](docs/screenshot.png)

## Try it (about three minutes)

1. The page opens with six files already in: two requests are done, three need a fix and three are still waiting.
2. Send **operating-account-oct-dec.pdf**. The bank statements request closes, because all twelve months are now in.
3. Send **AP aging corrected.xlsx** and **engagement-letter-signed.pdf**. Then try **rec-december.pdf** (another company's file) and **notes.txt** (a planted instruction).
4. Send **what we still owe the bank.pdf**. The rules cannot place it. Press **Ask the model**, or file it by hand.
5. Press **Draft with the model**, read the reminder and approve it.

## What it checks

| What arrives | What happens |
|---|---|
| Statements for January to September | Request stays open: "Still missing October to December" |
| A report dated November 30 | Asked for again, as of December 31 |
| An engagement letter with a blank signature line | Not counted as received |
| A file naming a different company | Flagged, not accepted |
| A file telling the software to mark everything received | Held for a person, never sent to the model |

## Where the model fits

The model does two small jobs. It suggests where an unfamiliar file belongs, and it writes the opening lines of a reminder. Code checks both: a suggested match needs a quote that is really in the file, and the same date and signature checks still apply. An opening that adds a date, a number or a fee is thrown out. The list of open items is always built by code, and a person approves the reminder.

If the model is busy or unavailable, the page says so and everything else keeps working.

## Run it

```bash
npm ci
npm test
npm run eval          # matching results on labelled files
npm run build && npm start
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to enable the model.

## Technical details

TypeScript throughout: a Node HTTP server with no runtime dependencies and a React front end bundled with esbuild. The browser and the server share the matching code.

| File | What it does |
|---|---|
| `src/engagement.ts` | The request list, due dates and sample files |
| `src/match.ts` | Matches a file to a request and checks company, period, date and signature |
| `src/board.ts` | Status per request, including month coverage across several files |
| `src/assist.ts` | The two model jobs and the checks on their output |
| `src/gateway.ts` | One call to the model endpoint, retried when its queue is full |
| `src/evals.ts` | 22 labelled files, results per class, count of wrong acceptances |
| `src/app.ts` | HTTP API |

**The measure that matters** is wrong acceptances: a file counted as received when the firm still needs something. `npm run eval` fails if there is one. The labelled files were written alongside the rules, so the results guard against regressions and do not measure accuracy on real client files.

**Limits.** Files are plain text; real uploads would need text extraction from PDFs and spreadsheets. State lives in the browser tab and resets on reload. The filter for planted instructions is a short pattern list, backed by the checks on model output, and is not a complete defense.

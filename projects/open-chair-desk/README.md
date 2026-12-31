# Open Chair Desk

A patient cancels. The front desk has to find someone who can take the time, ask them, and not book it twice.
This demo ranks a waitlist by fixed rules, drafts the text, waits for a person to send it, books only a plain
yes, and keeps a record of who did what.

**Live demo: [open-chair-desk.demo.tanglement.ai](https://open-chair-desk.demo.tanglement.ai)**

All patients, offices and prices are made up. No text is sent and no AI model is called. Nothing is saved.

## Try it

Press **Take the guided tour**, then **Next**. By hand:

1. Pick an opening. The list shows who can take it and why; **Left out, and why** shows the rest.
2. **Draft text**, then **Send text**. A visit above the dollar limit, or with unverified insurance, needs a manager first.
3. Play the patient: **Yes** books; anything that is not a plain yes or no goes to the front desk.
4. Change the rules or add a made-up person to the waitlist.

## What the rules do

- No consent to texts, texted too recently, wrong chair, too long for the opening or wrong office: left out.
- One open offer per opening. A late yes for a filled time books nothing and asks a person to call.
- STOP ends texting.

## Limits

Replies are matched against a short list of phrases in English; everything else goes to a person.
The score (share of the opening used, months overdue, days waiting) is one example, not a tested model.

## Stack

TypeScript and React; the built bundle is committed. A small FastAPI server serves it.

## Run

```
npm ci
npm test
npm run typecheck && npm run build
docker build -t open-chair-desk . && docker run -p 127.0.0.1:8080:8080 open-chair-desk
```

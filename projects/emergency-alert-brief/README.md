# emergency-alert-brief

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![incident queue with one crash card](docs/screenshot.png)

A 911 call-taker can get a crash report, a watch alert and a text about the same accident within a minute, and has to piece them together while someone waits. This demo joins them into one card: where, what happened, who to send, what to ask first, and the source of every fact. All data is invented.

## Try it

1. Open the page. Under the title it says **11 alerts became 7 incidents**, and the first card is the crash at Ferry Rd, built from 3 alerts.
2. Click **unknown, no street address** at the bottom of the queue. The text says the car went in the creek. The text rules find nothing, so **Ask first** starts with *What happened?*
3. Press **Read the messages with AI**. It takes up to 45 seconds. **What the AI read** shows what passed the check, and **Stopped by the check** shows what did not and why. The model is small, so its answer can differ. If it does not answer, the page says so.
4. In the box **Type a text to 911**, type `3 people hurt, smoke from the engine`, keep **crash, Ferry Rd at 4th Ave** selected and press **Send text**. The crash card now has 4 alerts and asks whether it is 2 or 3 people.
5. Read **Does each step earn its place?** at the bottom: cards, facts and open questions with each step switched on.

## Why it is built this way

- Every fact carries the words it came from, so a call-taker can check it in a second instead of trusting a summary.
- Code, not the model, decides what counts. An AI fact is dropped if its quoted words are not in a message, if the message says the opposite, or if the value is not on the dispatch list. AI facts are listed for the call-taker to judge and do not change the card.
- Alerts join only when they are close in place and time and describe compatible events. A fire and a chest pain call from one building stay separate.
- Each step is measured on the same labelled alerts, so a step that does not help can be removed.

## Technical details

- TypeScript on Node 22, server and browser. No runtime dependencies.
- `src/brief.ts` merges alerts and builds cards, `src/extract.ts` holds the text rules and the check, `src/llm.ts` calls an OpenAI-compatible endpoint set by `LLM_GATEWAY_URL`.
- Stateless: texts you add stay in your own page and are gone on reload.
- Tests cover merging, denial ("no fire"), the check on AI facts, the replay measurements and the server without a model. `npm run eval` prints the table and fails on a wrong join or a wrong fact.
- The labelled set has 11 alerts written for this demo. It is not evidence about real calls.
- Not included: real device feeds, sign-in, maps, dispatch systems.

```sh
docker build -t emergency-alert-brief . && docker run -p 127.0.0.1:8080:8080 emergency-alert-brief
```

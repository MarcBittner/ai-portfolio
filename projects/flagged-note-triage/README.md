# Flagged note triage

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://flagged-note-triage-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![SvelteKit](https://img.shields.io/badge/SvelteKit-FF3E00?logo=svelte&logoColor=white)](https://svelte.dev/)
[![Tailwind CSS 4](https://img.shields.io/badge/Tailwind_CSS-4-06B6D4?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)

When a computer writes up a doctor's visit, it can get a dose or a body side wrong. This app takes
the notes doctors flagged, shows what went wrong next to what was said in the room, corrects it,
and holds a note back while a known error is still in it.

**Live demo: [flagged-note-triage-demo.tanglement.dev](https://flagged-note-triage-demo.tanglement.dev)**

All patients, physicians and visits are invented.

![A flagged note beside the visit transcript, which gives a different dose](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flagged-note-triage/docs/main.webp)

## Try it

1. Press **Reset sample data**. With the first note open, press **Diagnose**. The note says 500 mg, the physician ordered 1000 mg, and both lines are marked.
2. Press **Replay evaluation set**. With the guards off, no error is caught.
3. Press **Apply fix**. The sentence is corrected, the page says who wrote the correction, and the dose guard turns on. The replay now catches both dose errors.
4. Press **Sign and send to EHR** twice. The first press files the note. The second says it is already filed.
5. Pick the note `Video visit, cough` and press **Sign and send to EHR**. It is refused: the note reports a lung exam that did not happen.

## What it does

| Part | What it does |
|---|---|
| Physician flags | Five visit notes, each with the complaint and its state: flagged, ready to sign or filed |
| Generated note | The note by section, with the wrong sentence marked |
| Visit transcript | What was said, with the line that shows the error |
| Evaluation set | Runs 13 labelled notes through the guards that are on, and counts errors caught and false alarms |
| FHIR R4 DocumentReference | The document that was filed, as sent |

## How the AI is kept honest

- **Fixed rules find the errors.** They look for five kinds: wrong dose, wrong side, a symptom denied that the patient reported, an exam that was not done, and an order missing from the plan. They work from short word lists, so a drug or symptom outside the lists goes unseen.
- **A model draft has to pass the same rule that caught the error.** It must also be one short line that holds the right fact. The rule reads facts, not meaning: a stand-in model's "Stop metformin 1000 mg twice daily." was accepted, so a physician still has to read the note.
- **The correction works without a model.** If the model fails or its draft is refused, code corrects the sentence by a fixed rule for each kind of error, and the page names the source. This covers the same five kinds of error and no others.
- **A note with a known error is not sent.** The send step runs the five checks itself, whether or not the guards are on. It stops only what the word lists can see.
- **Sending the same note again makes no second copy.** The document key is made from the note text. Changed text gets a new key and files as a new document, and a reset empties the store.

![The corrected note filed to the record system, with the dose guard on](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flagged-note-triage/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> K[SvelteKit app]
  K --> C[Rule checks]
  K -->|one sentence to correct| M[Optional model gateway]
  M -->|draft| C
  C -->|note with no finding| E[Stand-in health record store]
  C -->|finding| B
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, SvelteKit, Svelte, Tailwind CSS 4 |
| Server | Node 22, state in memory |
| Record format | FHIR `DocumentReference` |
| AI | A chat-completions gateway, if one is set with `LLM_GATEWAY_URL` |
| Tests | Vitest |

## Run it

Needs Node 22. No database and no key. The page opens on port 5173.

```bash
npm ci
npm test
npm run dev
```

## Technical details

- **Privacy:** there is no sign-in, and visitors share one set of notes. When a model address is set, the sentence, the reason and the matching line of the transcript are sent to it, with the visitor address from the forwarding header.
- **Model request:** it sends no model name and no key, so the gateway has to choose the model. It gives up after 25 seconds.
- **Data:** the notes, transcripts and 13 test cases are written in the code. A restart or **Reset sample data** brings them back.
- **Tests:** 8 tests cover the rules, the repair with and without a model, refused drafts, and single filing.
- **Not included:** a real health record system, sign-in, audio, or a check of the parts of a note outside the five rules. This is not a medical device.

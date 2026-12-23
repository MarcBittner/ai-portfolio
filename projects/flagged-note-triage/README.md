# flagged-note-triage

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://flagged-note-triage-demo.tanglement.dev

![flagged note beside its visit transcript](docs/screenshot.png)

Software writes a draft note after a patient visit, and sometimes it gets a fact wrong: a dose, a left or a right, a referral that vanishes. This screen takes the physician's complaint, shows which line is wrong and what was really said, corrects it, and only then files the note in the medical record. All patients, physicians and visits are invented.

## Try it

1. Press **Reset sample data**, then choose **Diabetes follow-up** and press **Diagnose**. A red box reads **Wrong medication dose**, with the wrong line and the spoken order highlighted.
2. Press **Replay evaluation set**. Every guard is **Off** and catches nothing.
3. Press **Apply fix**. The plan now says 1000 mg, a line says who wrote the correction, and the dose guard shows **2 of 2** errors caught.
4. Press **Sign and send to EHR**. The note is filed and the record that was sent appears below. Press it again: no second copy is made.
5. Choose **Video visit, cough** and press **Sign and send to EHR**. It is refused, because the note reports a lung exam that never happened. Press **Apply fix**, then send it.

## Why it is built this way

- A language model may write the correction, but code decides whether to keep it. A draft that drops the fact or repeats the error is replaced by a plain rule correction, and the screen says which one you got.
- Each failure type is its own check, so a fix for one can be replayed against labelled cases, including clean ones, to count both catches and false alarms.
- Filing runs every check, whether or not its guard is on. A disabled button is not a safety control.
- Filing is keyed on the note's content, so a retry returns the first record instead of creating another.

## Technical details

- SvelteKit 2 with Svelte 5 and TypeScript, Tailwind CSS 4, Node 22 (`adapter-node`). REST routes under `/api`.
- Checks are rules over the transcript (`src/lib/server/checks.ts`) with a small fixed vocabulary of drugs, body parts, symptoms, exams and orders. They are not general clinical language understanding.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the rule correction is used.
- The EHR is an in-process stand-in that accepts a FHIR R4 `DocumentReference`. No real system is connected.
- Data lives in memory, resets on restart and is shared by visitors. There is no sign-in and no database.
- Tests (Vitest): each sample failure is found, fixed and re-checked, bad model drafts are rejected, filing is refused and then happens once, and the replay counts.

```sh
docker build -t flagged-note-triage . && docker run -p 8080:8080 -e ORIGIN=http://localhost:8080 flagged-note-triage
```

# member-provider-support-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://member-provider-support-desk-demo.tanglement.dev

![support desk screen](docs/screenshot.png)

A support coordinator at a mental health service answers members and providers by phone, chat and email all day. Each contact needs the right person checked, the task done, and an accurate record. This desk puts the queue, the chart and the record on one screen, and drafts the case note for the coordinator to review. All people and data are invented.

## Try it

1. The first call, **Move Thursday therapy appointment**, is open. Enter **Date of birth** `1991-04-17` and **ZIP code** `97214`, then press **Verify**. The chart opens.
2. Choose **New time** `Thu 15:30` and press **Record outcome**. Press **Draft case note**, fill **What you checked**, then press **Sign to chart**. The note appears in the chart.
3. Click **Provider asks for therapy records**. Enter **Provider code** `NFP-4471` and **Member date of birth** `1995-06-23`, then **Verify**. Choose **Action** `Send records now` and **Record outcome**. It is blocked: the consent on file names someone else.
4. Click **Caller says they do not feel safe**. Choose **Action** `Warm transfer to on-call clinician` and **Record outcome**. No identity check stands in the way.
5. Press **Shift handoff report**. Every contact is listed with its status and next step.

## Why it is built this way

- The chart stays closed until identity is verified, because the record is private health information.
- A caller at risk is the one exception. Safety comes before verification.
- Code decides what is allowed (consent, duplicate accounts, required form fields). A refused action says why, so the coordinator can tell the caller.
- A language model writes drafts from the recorded facts only. Code rejects a draft with medical advice or a number that is not in the record, and uses a plain template instead. Nothing reaches the chart until the coordinator edits it or writes what was checked.

## Technical details

- Python 3.11 and FastAPI, with one static page. API docs at `/docs`.
- State is held in memory, one copy per visitor, and resets on restart.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Tests (pytest): identity check, crisis transfer, consent block, missing form field, duplicate account, rejected AI drafts, and one call through to a signed note.
- Not included: real telephony or chat transport, sign-in, a database.

```sh
docker build -t support-desk . && docker run -p 8080:8080 support-desk
```

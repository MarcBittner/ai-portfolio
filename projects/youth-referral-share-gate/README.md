# Youth Referral Share Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://youth-referral-share-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A 17-year-old writes that she needs a place to live. An AI assistant drafts the referral, and puts her foster
care history and her medication in it. This app stands between the assistant and the partner agency. It lets
out only what the partner needs and she agreed to, and calls a person when the message is about danger.

**Live demo: [youth-referral-share-gate-demo.tanglement.dev](https://youth-referral-share-gate-demo.tanglement.dev)**

The young people, agencies and messages are invented. Nobody is contacted.

![Eight facts in the assistant's draft, four of them held back with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/youth-referral-share-gate/docs/screenshot.png)

## Try it

1. Open the page. The assistant wanted to share eight facts about Maya, four may leave. Each one has a reason. Its text message is stopped, because Maya wrote that somebody sees her phone.
2. Press **Approve and send**. The agency gets the referral, but its answer is lost. The **Outbox** says **No answer yet**.
3. Next to Key Street Housing, press **Withdraw**. Then press **Let time pass to** and the time of the next try. The retry is not sent, and the row says **Call: have it deleted**.
4. Press **Lena, 16: asks for a ride tonight**. She mentions being hit. The draft is on hold, a worker is paged, and Lena sees an answer written by staff.
5. Change a message and press **Read this message**, or open **Edit the assistant's draft** and try to get a secret past the gate.

## What it does

| Part | What it does |
|---|---|
| What may leave | Each fact in the draft: shared or held back, and why |
| What Maya agreed to share | Consent per agency, with an end date, to record or withdraw |
| Outbox | Tries, retries and the calls a staff member must make |
| The partner's side | What really arrived, which a real team could not see |
| Run the stored cases | Five messages with an answer written down by hand |

## How the AI is kept honest

- **The assistant proposes, code decides.** A fact leaves when the agency's service needs it, the person agreed, and it stands in the record or the message. The assistant's free text to an agency is dropped. The limit: the lists of needs are only as good as the people who write them.
- **Danger wins over the draft.** Word lists look for harm in the message itself, so a calm draft does not hide it. They will miss some messages and stop some harmless ones.
- **Consent is checked again at each try.** It can end between the approval and the retry. If an answer was lost, the agency may already have the data, so the app asks for a phone call.
- **It works without a model.** With `LLM_GATEWAY_URL` set, a model writes the draft for changed messages. Otherwise plain rules do, and the page says which one you see.

![A retry stopped after consent was withdrawn, next to what the partner already has](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/youth-referral-share-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  M[Message and record] --> A[Assistant: model or plain rules]
  A -->|proposed tool calls| G[Gate]
  M --> G
  G -->|danger| P[Page a worker]
  G -->|allowed fields only| O[(Outbox in SQLite)]
  O -->|consent asked again, same key| T[Pretend partner]
  O -->|no answer, or consent ended| S[Staff calls]
```

## Stack

| Layer | Choice |
|---|---|
| API and rules | C#, ASP.NET Core |
| Storage | SQLite |
| Page | React, TypeScript, Vite |
| Tests | xUnit, Vitest |

## Run it

Needs Docker.

```bash
docker build -t youth-referral-share-gate .
docker run -p 8080:8080 youth-referral-share-gate
```

Tests, with the .NET SDK:

```bash
dotnet test tests/ShareGate.Tests
```

## Technical details

- **Privacy:** the database holds the record, the outbox and the pretend partner's inbox of each visitor. The message is not written to it, and a test looks for it in the file. With a model connected, it gets the message and the facts that some agency may need, but not health, school or foster care status. A message about danger is not sent to it.
- **Visitors:** each browser tab has its own copy of the sample. The newest 300 are kept.
- **Retries:** after 5, 30 and 120 minutes on the sample clock, then a staff member calls. The key is made from the person, the agency and the facts, so a second press does not make a second referral.
- **Text messages:** nothing about the case, no promise, and none from 21:00 to 8:00.
- **Model settings:** `LLM_GATEWAY_URL`, `LLM_GATEWAY_KEY` and `LLM_MODEL`, for an OpenAI-compatible address.
- **Limits:** word lists are in English. Real consent law for minors differs by state and is not modelled: here a staff member approves every referral for someone under 18.
- **Not included:** sign-in, staff roles, real agencies, real text messages.

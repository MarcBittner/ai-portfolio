# Care decisions made on time, with a letter people can read

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://service-request-decision-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4)](https://learn.microsoft.com/dotnet/csharp/)
[![.NET 8](https://img.shields.io/badge/.NET-8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/apps/aspnet)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

When an older adult asks for more help, such as extra home care hours, the care team has 3 days to
answer. Several people must review the request first, and the person is owed a plain letter. This
desk shows what is due, holds the decision until the reviews are in, and drafts the letter.

**Live demo: [service-request-decision-desk-demo.tanglement.dev](https://service-request-decision-desk-demo.tanglement.dev)**

All people, requests and dates are invented.

![The request queue with what each request waits on and its clock](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/service-request-decision-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. **Request queue** lists five requests, the most urgent first: one is overdue and one is due today.
2. Press the request for home care hours. **Approve** and **Deny** are disabled, because the social work review is missing. Press the button that signs the social work review, and both open.
3. Type a reason in **Reason (needed to deny or extend)** and press **Deny**. Without a reason the desk refuses.
4. Press **Draft participant letter with AI**. A letter appears, with a line that says who wrote it. Without a model, or if the draft fails the checks, it is the standard template. Press **Approve letter**. Nothing is sent.
5. Open **Rewrite check**. It lists 14 past requests and marks those the old page dated later than the real deadline.

## What it does

The app has two tabs. A request opens beside the queue.

| Part | What it does |
|---|---|
| Request queue | Open and decided requests, what each waits on, and days left |
| Request detail | Reviews, decision, one extension, the letter and the history |
| Rewrite check | The old due date rule beside the new one |

## How the AI is kept honest

- **The app leaves the participant's name out of the prompt.** The model writes `[NAME]`, and the server puts in the first name afterwards. The reason for a denial is sent as typed. If you type a name there, the model sees it.
- **A draft has to pass fixed checks.** Code looks for the decision and the service, and in a denial also for the word "appeal". It refuses common forms of diagnosis codes, phone numbers, links and blanks. It looks for words, not meaning. In a trial, "There is no appeal." passed, so a person still has to read the letter.
- **A failed draft falls back to a template.** The desk then shows the standard letter and says why. The template carries your reason word for word, and that text is not checked.
- **No decision before the reviews are in.** The server refuses it, not only the disabled buttons. It also refuses a denial without a reason, a second extension, and an extension after the deadline. There is no sign-in, so any visitor can sign for a reviewer.
- **The rewrite is compared with the page it replaces.** The old rule skipped weekends, while the deadline counts calendar days. Both run side by side on the same dates. This covers the due date only, on made-up requests.

![The rewrite check with the dates that differ](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/service-request-decision-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[React page] --> A[Minimal API]
  A --> R[Rules: reviews, reasons, extension]
  A --> C[Clock: new and old due date]
  A --> L[Letters]
  L -->|facts without the name| M[Language model]
  M -->|draft| K{Checks}
  K -->|pass| F[Name filled in]
  K -->|fail or no model| T[Template] --> F
  R --> S[(SQLite in memory)]
  F --> S
```

`Models.cs`, `Clock.cs` and `Letters.cs` hold the rules. The old page is kept in `legacy/ServiceRequest.aspx.cs` to read, not to run.

## Stack

| Layer | Choice |
|---|---|
| Server | C#, .NET 8, ASP.NET Core minimal API |
| Database | SQLite in memory, through Microsoft.Data.Sqlite |
| Screen | React 18, TypeScript, Vite |
| Tests | NUnit and Vitest |

## Run it

Needs Docker. For the tests, also the .NET 8 SDK and Node.js. Run from this folder, then open http://localhost:8080.

```sh
docker build -t service-request-decision-desk .
docker run -p 8080:8080 service-request-decision-desk
```

The tests:

```sh
dotnet test tests/RequestDesk.Tests
cd web
npm ci
npm test
```

`LLM_GATEWAY_URL` turns the model on. The app calls `/v1/chat/completions` there and sends no key and no model name.

## Technical details

- **Privacy:** made-up people only. The model gets the service, the decision and the reason.
- **Deadline:** 3 calendar days, or 8 with an extension. It is modelled on a US federal rule, 42 CFR 460.121, and simplified.
- **Limits:** visitors share the data, and a restart restores the sample. How many of the 14 dates differ depends on the day you look.
- **Tests:** 12 NUnit tests cover dates, reviews, extension, letter checks and the API. A Vitest test covers the clock wording.
- **Not included:** sign-in, real records, health privacy controls, sending letters.

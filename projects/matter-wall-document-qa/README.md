# Legal document Q&A that respects ethical walls

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://matter-wall-document-qa.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-239120)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4?logo=dotnet&logoColor=white)
![.NET 8](https://img.shields.io/badge/.NET-8-512BD4)
![xUnit](https://img.shields.io/badge/tests-xUnit-555555)

A law firm sometimes has to screen a lawyer from a client's files, called an ethical
wall. This app answers questions about a small set of documents, searches only what the
chosen person may open, and cites the page.

**Live demo: [matter-wall-document-qa.demo.tanglement.ai](https://matter-wall-document-qa.demo.tanglement.ai)**

The firm, people, clients and documents are invented.

![An answer about a purchase price with the cited page highlighted](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/matter-wall-document-qa/docs/main.webp)

## Try it

1. Press **1. Partner asks the price**. The answer cites page 2 of the letter of intent, and the quoted sentence is highlighted.
2. Press **2. Walled associate asks the same**. The reply is "No answer found in the documents you can open." A wall closes the acquisition matter to the associate.
3. Press **3. Wall goes up mid-answer**. Walls go up while the answer is being prepared, and the answer is discarded.
4. Press **4. Run the evaluation**, then **Remove the filter**. The release gate fails, with leaks counted by class.

## What it does

The app is one page.

| Part | What it does |
|---|---|
| Ask | Takes a person, the app the question comes from, and a question |
| What this person can open | Marks each document open or closed, with the reason |
| Audit log | Lists logged questions by person, app, status and pages cited |
| Evaluation | Runs labelled cases with and without the permission filter |
| Reset walls | Puts back the starting wall |

The choices under **From**, such as the add-ins, are labels on one API.
They are not real add-ins.

Without a model, the answer is a sentence copied from a matching page. Matching is by
keywords, so it can quote a sentence that does not answer the question.

## How the AI is kept honest

A model is optional. Tick **use a language model** to let one word the answer when search finds a page.

- **Search runs inside the chosen person's permissions.** The policy store builds a list of documents that person may open, and pages are ranked from that list before a model sees them. The limit: there is no sign-in, so a visitor can choose the partner.
- **An ethical wall is checked first.** A wall on a matter is tested before matter membership, group or a document's list of names. The limit: the app does not detect conflicts. Walls are set in the code or raised through the demo.
- **Access is read again before an answer is shown.** If a document behind the draft has closed, the draft is discarded. The limit: a wall raised after the answer is on screen does not remove it. Past 500 visitors, a session clear can let a draft through.
- **A model answer needs a real quote.** It is rejected if the quote is not on the cited page, or the answer has a run of ASCII digits that the retrieved pages lack. The limit: the wording is not checked, so a wrong amount in words passes.

![A wall raised mid-answer, with the draft discarded](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/matter-wall-document-qa/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[ASP.NET Core API]
  A --> P[Policy store: scope]
  P --> S[Search inside scope]
  S --> D[Draft: quoted sentence or model]
  D -.optional.-> M[Chat completions endpoint]
  D --> C[Release check]
  C --> L[Audit log in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Server | C# on ASP.NET Core, .NET 8 |
| Page | One HTML file with its script inline |
| Data | Documents and permissions in code, no database |
| Model | A chat completions endpoint, called when set, ticked and a page is found |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK. Then open http://localhost:8080, unless `PORT` is set.

```bash
cd projects/matter-wall-document-qa
dotnet test tests/MatterQa.Tests
dotnet run --project src/MatterQa.Api --urls http://localhost:8080
```

To try a model, set `LLM_GATEWAY_URL` to the address of an endpoint that serves
`/v1/chat/completions`. The app sends it no API key and no model name.

## Technical details

- **Privacy:** there is no sign-in. Use invented data only. A model call includes the question, the retrieved page text and titles, and a visitor id from the browser.
- **Audit:** entries hold no question or document text. Page views and new walls are not logged. It lives in memory.
- **Bad model replies:** some, such as one with a null source, return a server error.
- **Evaluation:** it uses the built-in quoting answerer and a fresh set of walls, not the ones you raised.
- **Data:** five documents in three matters, and four people.
- **Input:** a question can hold up to 300 UTF-16 units.
- **Endpoints:** `GET /health`, `/api/state`, `/api/page`, `/api/audit`, `/api/eval`, and `POST /api/ask`, `/api/walls`, `/api/reset`.
- **Not included:** an identity provider, real add-ins, a document store.

# What may an AI draft tell a partner about a young person?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://safe-handoff-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4)](https://learn.microsoft.com/dotnet/csharp/)
[![.NET 10](https://img.shields.io/badge/.NET-10-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/apps/aspnet)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

For staff who refer young people and families to partner agencies. An AI prototype turns a request
into an email and a text, and tells both too much. This app decides which facts may leave, and finds
out whether the partner got them.

**Live demo: [safe-handoff-desk-demo.tanglement.dev](https://safe-handoff-desk-demo.tanglement.dev)**

All people, partners and messages are invented.

![A prototype's email and text with six faults marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/safe-handoff-desk/docs/screenshot.png)

## Try it

1. Dez's request is open: 6 things in the draft must not leave. Press **Run it through the checks**. Eight facts can go to the partner. Foster care, health and court stay here.
2. Press **Approve and send**. The partner's system saves the handoff and goes silent. The page says nobody knows yet, and Dez has been told nothing.
3. Press **Ask the partner**. They have one copy. Only now does a text go out. It names nobody, because a cousin picks up that phone.
4. In the table, untick **Where they sleep now**. Dez took a yes back, and the partner still has it. Press **Ask the partner to remove it**.
5. Open Tavi and press **Run it through the checks**. The message speaks of danger, so nothing leaves. **I read danger here: stop it** does the same by hand.

## Screens

| Screen | What it does |
|---|---|
| Prototype draft | The email and text a one-prompt draft would send, with each fault marked |
| Checked handoff | The facts that go, the note, the text, and one row per fact with the reason |
| Write your own | Your message goes through the same rules. Nothing counts as agreed until you tick it |

## How the AI is kept honest

- **The step that writes is not shown what is held back.** The model first reads the message for facts. A second call writes the partner note from the released facts alone. The limit: the reading step sees the whole message, unless word rules find danger first.
- **A model fact needs a real quote and a listed value.** Code drops a fact whose quote is not in the message or whose value is not on the list. The limit: a real quote can be read wrongly, so a person approves.
- **Notes are read before they leave.** Code looks for held topics, unknown numbers, names and links, in the model's note and in yours. The limit: it knows English word patterns, and new wordings can pass.
- **The model can add a stop but not lift one.** Word rules run too, and the stricter reading wins. The limit: both can miss danger, so a person can stop a handoff too. False alarms also stop.
- **No model writes to a young person.** Texts are fixed sentences in the code. The prototype draft can hold a model's text, only shown.

![The partner gave no answer, so the state is unknown and no text went out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/safe-handoff-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[ASP.NET Core app]
  A --> R[Word rules and release rules]
  A -->|message, then released facts| L[Model, optional]
  A --> D[(SQLite: requests and sends)]
  A -->|PUT, GET, DELETE by key| P[Simulated partner system]
  P --> Q[(SQLite: partner copies)]
  S[Background check] --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | C#, .NET 10, ASP.NET Core, a background service |
| Data | SQLite, one file for the desk and one for the partner |
| Page | TypeScript, React 19, Vite |
| Model | An OpenAI-compatible address in `LLM_GATEWAY_URL`, optional |
| Tests | xUnit against the running app, Vitest for the page |

## Run it

Needs the .NET 10 SDK and Node 22.

```bash
cd projects/safe-handoff-desk
cd web
npm ci
npm run build -- --outDir ../src/SafeHandoff/wwwroot --emptyOutDir
cd ..
dotnet test tests/SafeHandoff.Tests
PORT=8080 dotnet run --project src/SafeHandoff
```

Then open port 8080. Or build the image: `docker build -t safe-handoff-desk .`

## Technical details

- **Release rule:** a fact goes when the person said yes for this partner and the partner uses it. A needed fact without a yes blocks the handoff. Two amounts wait for a pick.
- **Sending:** the state is saved before the call. One key per request keeps the partner at one copy. A change after the approval is refused. After a restart the app asks, and does not resend.
- **No answer:** the app asks again by itself after 60 seconds. If nothing arrived, a person presses **Send again**.
- **Privacy:** each visitor has a separate copy, deleted by **Reset sample data** or after 2 hours without a visit. The partner's copies go after 4 hours. The log holds no message text.
- **Model:** `LLM_MODEL`, `LLM_API_KEY`, `LLM_TIMEOUT` and `LLM_DAY_CAP` are optional. If it fails, word rules take over and the page says so.
- **Tests:** one test tries 8192 mixes of sample, partner and agreement, and looks for a topic that left without a yes.
- **Not included:** sign-in, real email or text delivery, and who may agree for a minor. The word rules are not a clinical or legal screen: they caught 3 of 12 new danger messages in the last try. Those are listed now, others are not.

# Lab to Core handoff call

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lab-to-core-handoff-call-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![.NET 10](https://img.shields.io/badge/.NET-10-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

An R&D team builds prototypes for virtual desktops, partly with coding agents. The product team can
take one at a fixed date. Its scorecard is full of green ticks, but some were earned on code that
has changed since. This page says which prototype can go, what must be proved again, and which small
change would cost the date.

**Live demo: [lab-to-core-handoff-call-demo.tanglement.dev](https://lab-to-core-handoff-call-demo.tanglement.dev)**

The prototypes, people, runs and figures are invented.

![The handoff call for three prototypes, with ticks once earned next to ticks still proved](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lab-to-core-handoff-call/docs/screenshot.png)

## Try it

1. Read the advice: hand over **Host drain forecast**. It has 7 of 8 ticks, and 3 are still proved.
2. Press the yellow **Merge it and see**. A coding agent splits one class into smaller ones. The advice turns to leaving the opening empty, because three Monday mornings must be watched again.
3. Set **Engineer hours a day** to `16`. The fix takes a day less and the handoff holds again. Then press **Reset sample data**.
4. Press **Device health agent**. It has 9 of 9 ticks and misses the date by 3 days, however many people help. Set the rule for B6 to **prove it or carry it, the cheaper**. It now takes the opening, with 60 hours of help owed.
5. Press **Write the handoff record** for the page that both teams sign.

## What it does

| Part | What it does |
|---|---|
| Hand over | The advice, with the reason each other prototype waits or stops |
| Still proved | Ticks once earned next to ticks that hold on today's build |
| Builds, oldest to newest | The run behind a tick and the change that ended it |
| Cheapest way to ready | Fixes, the freeze date, the runs and the risks to carry. Record a run and the plan follows |
| Changes waiting to merge | Merge now, before the freeze, or hold |
| Add newer builds from git | Reads the output of `git log` |
| Add a run from a lab note | Turns a written note into a run that you confirm |
| Use your own data | The whole case as JSON, to edit or load |

## How the AI is kept honest

- **An agent cannot approve its own work.** When the same agent wrote the code and the test, a pass does not count until a person has read the test. The limit: agents are known by name, "agent" in front or "[bot]" inside.
- **Running a test again until it passes is not proof.** A failure and a pass on unchanged files count as a failure that needs a fix. The limit: the page only knows the runs it is given.
- **A change ends the proof of what it touches.** Each criterion lists the paths it depends on, for one platform or for all. The limit: a dependency missing from that list is not seen.
- **What the model reads is checked against the note.** Build, date, load, platform and test author must be in the note, or the field stays empty. The page says whether a model or fixed word rules read it. The limit: the choice of criterion is the model's, so a person confirms it.

![After one small merge the opening stays empty](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lab-to-core-handoff-call/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps the data] --> A[ASP.NET Core]
  A --> E[Evidence.cs: does a run still count]
  E --> P[Planner.cs: cheapest plan]
  P --> D[Decision.cs: who takes the opening]
  A --> G[GitLog.cs]
  A --> N[LabNote.cs: read and check]
  N -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | C# on .NET 10, ASP.NET Core |
| Page | React 18, TypeScript, Vite |
| Data | None on the server; the browser keeps the case |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | xUnit, Vitest |
| Container | Docker |

## Run it

Needs Docker. The tests need the .NET 10 SDK and Node 22.

```bash
cd projects/lab-to-core-handoff-call
dotnet test tests/HandoffCall.Tests
cd web
npm ci
npm test
cd ..
docker build -t lab-to-core-handoff-call .
docker run --rm -p 8080:8080 lab-to-core-handoff-call
```

Then open http://localhost:8080.

## Technical details

- **Plan:** each combination of fixes, runs and carried risks is priced, so the plan is the cheapest within the limits. A fix also reopens the proofs whose files it touches. A test compares it with a plain search on 60 random cases.
- **Time:** one team, fixes first, then runs. A lab takes one run at a time.
- **Worth:** the yearly amount counts at 60% when a customer signed, 25% when one asked, 5% when it is our own guess. The shares are assumptions.
- **Limits:** 6 prototypes, 16 criteria, 12 checks and 6 fixes each, 600 kB of data. A plan assumes that each run passes.
- **Privacy:** the server stores and logs no case. With a gateway set, the lab note, the criteria and the first address in the forwarding header go to it; mail addresses in the note are masked. `LLM_MODEL` and `LLM_API_KEY` are optional.
- **Not included:** sign-in, a link to a code host or test system, and shared editing.

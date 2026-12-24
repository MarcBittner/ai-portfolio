# On-call Rota Repair Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://oncall-rota-repair-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-.NET_8-512BD4)](https://dotnet.microsoft.com/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4?logo=dotnet&logoColor=white)](https://learn.microsoft.com/aspnet/core/)
[![React](https://img.shields.io/badge/React-TypeScript-3178C6?logo=react&logoColor=white)](https://react.dev/)

For the manager of an application support team. An on-call rota can have a name in every box and still fail at 3 a.m., because the person who
answers cannot fix that client's application, or their contract does not allow the hour. This desk
finds those holes before the rota is published. Then it builds one that holds, or says what must change first.

**Live demo: [oncall-rota-repair-desk-demo.tanglement.dev](https://oncall-rota-repair-desk-demo.tanglement.dev)**

The sample team, its clients and their numbers are invented.

![A full rota with four numbered problems](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/oncall-rota-repair-desk/docs/screenshot.png)

## Try it

1. Read the first screen. The rota has 16 of 16 seats filled, and 4 things break. One is easy to miss: US clocks change on 14 March, so the night shift starts at 05:30 in India, before the contracts allow.
2. Press **Find a rota that holds**. No arrangement of names works. Under *Hold the handover at 18:30 India time*, press **Do this**.
3. Press **Find a rota that holds** again. Compare **Least change** (4 seats move), **Fairest load** and **Lowest cost**, then press **Use this rota**. You get a list of who to tell.
4. Under *Someone just dropped out*, press **Use a sample message**, **Read the message** and **Mark as away**. It comes from the night primary of week 2, so the rota breaks again. Repair it the same way.
5. Open **New client** and press **Test the three levels**. A 15 minute promise is a no, 60 minutes needs changes first, and business hours fit today.

## Screens

| Screen | What it does |
|---|---|
| Rota | Shows who can fix each application in every shift, what breaks, three repaired rotas, and each person's load, hours and cost. Press a name to see who else could take the seat |
| New client | Tests a support agreement at three service levels against the rota, the contracts and the budget |
| Weak points | Takes each engineer away in turn, counts the promises that break, and names the cross-training that helps most |
| Team and agreements | Edit skills, contracts, hours lent to projects and response times, or paste your own team from a spreadsheet |

## How the AI is kept honest

- **The model only reads the message.** It turns a pasted note into a name and dates. Rules and search decide everything about the rota.
- **Its answer must be traceable.** Code checks that the person is in the team and in the message, that the quoted words are there, and that the dates touch the plan. A date the message does not spell out is marked for you to confirm.
- **It works without a model.** If none answers in 12 seconds, or a check fails, built-in rules read the dates. They know plain dates such as 9 to 12 March, not "next Tuesday". The screen says which one did, and why.
- **No rule is bent to fill a seat.** When no allowed person is left, the seat stays empty and the broken promise is counted. You can still put a name in by hand, and the desk then says what it breaks.
- **The repair is tested against brute force.** On 60 random small teams, each of the three goals must equal the best permitted rota. Those teams have 4 people and 2 weeks. Larger plans are not compared this way.

![Three repaired rotas and what changes for people](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/oncall-rota-repair-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React screens, plan kept in the browser] -->|whole plan| A[ASP.NET Core API]
  A --> V[Limits and validation]
  V --> C[Checker: skills, contracts, clocks, rest]
  V --> D[Advisor: what if] --> S[Solver: branch and bound]
  D --> C
  A -->|pasted message| M[Model or built-in rules] --> K[Checks in code]
```

## Stack

| Layer | Choice |
|---|---|
| Back end | C#, ASP.NET Core on .NET 8, no solver library |
| Front end | React 18, TypeScript, Vite |
| Model | Any OpenAI-compatible address, optional |
| Tests | xUnit, Vitest |

## Run it

Needs Docker.

```bash
docker build -t oncall-rota-repair-desk .
docker run -p 8080:8080 oncall-rota-repair-desk
# optional: -e LLM_GATEWAY_URL=... -e LLM_MODEL=... -e LLM_API_KEY=...
```

## Technical details

- **Rules:** at 15 minutes the primary must be able to fix the application alone; at 60 minutes the backup may. Leave, allowed hours and nights are read on each person's own clock. Nobody is on call two weeks running.
- **Load:** expected call hours plus 4 for each week on call, doubled at night. Both are choices, set in `Checker.cs`.
- **Privacy:** the plan lives in your browser. The server stores nothing, so a restart loses nothing and visitors cannot see each other. A pasted message goes to the model only if one is configured.
- **Limits:** 14 engineers, 12 applications, 6 weeks. The search is capped. If an option is not proven best, its row says so. What-if answers use a smaller cap.
- **Simplified:** a week on call is not split, so one day of leave rules out the week. Expected calls are averages you enter, not a forecast.
- **Tests:** worked examples of the rules, the clock change, the repair, wrong model answers and bad pastes.
- **Not included:** sign-in, a link to a ticket system or calendar, public holidays, business hours cover.

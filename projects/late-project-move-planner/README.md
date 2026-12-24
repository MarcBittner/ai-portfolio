# Late Project Move Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://late-project-move-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-512BD4)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4)
![.NET 10](https://img.shields.io/badge/.NET-10-512BD4)

A project at one subsidiary is late, and the site asks for more developers. More people can make
it later still, and they are taken from someone else's project. This planner works out who to
move, when each project then lands, and what slips because of it.

**Live demo: [late-project-move-planner-demo.tanglement.dev](https://late-project-move-planner-demo.tanglement.dev)**

The resort group, its projects, people and costs are invented.

![Three choices for a late project, with the landing week and cost of each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/late-project-move-planner/docs/screenshot.png)

## Try it

1. Open the page. **Cash reporting rewrite** lands in week 12, and its fixed date is week 10. **Move nobody** costs $200k in late weeks.
2. Press **Send the people they ask for**. The project now lands in week 13 and the total is $410k. The three have no gaming licence for that site, join in week 9 and still have to learn the code.
3. Press **Best moves**. Two people move, the project lands in week 10 and the total is $55k. The panel names what slips: the room service app, by one week.
4. Under **Change the facts**, tick **Do not move** for `I4 employee`. Press **See why** in the bar that appears. The advice is now a different pair at $145k, and the box says why the last one fell.
5. Under **Use your own projects and people**, edit the lines or paste your own, and press **Use this data**. **Reset sample data** brings the sample back.

## What it does

| Part | What it does |
|---|---|
| Choices | Compares moving nobody, granting the request, the best moves and your own moves |
| When each project lands | Landing week, due week and cost for each project, next to where it lands if nobody moves |
| Who moves, and why it works or not | When each person joins, when they become productive and what their old project loses |
| Check the arithmetic, week by week | The sum behind a landing week, one line a week |
| Everyone who could help | Each person with the right skill, moved alone, best first |
| Note for the site heads | The chosen decision as text to copy |

## Why it is built this way

- **People are not counted as equal.** Someone new to the code learns for four weeks, and each learner costs the team half a person-week a week. With nobody there to teach, learning takes twice as long. These are rules of thumb, not measurements, and you can change them on the page.
- **A licence takes time.** On a project that needs a gaming licence, a person without one stays on the old project until it arrives. The wait is one number for each site.
- **The donor project is part of the answer.** A borrowed person goes back when the late project is done and needs a week to settle. Each week it lands past its due date is in the total, and a slip inside the due date is named without a cost.
- **The search does not sample.** It plays out the allowed plans of up to three moves. When there are more than 150,000 of them it tries fewer moves at a time and says so. Moves start now, so a chain of later moves is not found.
- **Fixed dates come before money.** A plan that keeps more fixed dates wins at a higher cost. The page also shows how much more work the project can turn out to need before its date is lost.

![The advice after one person may no longer be moved](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/late-project-move-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page: facts, choices, note] -->|projects, people, rules| A[ASP.NET Core API]
  T[Pasted lines] --> A
  A --> C[Input checks]
  C --> P[Planner: allowed plans of up to three moves]
  P --> S[Week by week simulation]
  S -->|landing weeks, cost, reasons| B
```

## Stack

| Layer | Choice |
|---|---|
| Server | C# on .NET 10, ASP.NET Core minimal API |
| Page | HTML, CSS and JavaScript with no framework |
| Tests | xUnit, with the API tested through the real request pipeline |
| Packaging | One Docker image |

## Run it

Needs Docker, or the .NET 10 SDK for the tests.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/late-project-move-planner
dotnet test tests/MovePlanner.Tests
docker build -t late-project-move-planner .
docker run -p 8080:8080 late-project-move-planner
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the server stores no portfolio. Your version is kept in your own browser until you press **Reset sample data**.
- **Limits:** 12 projects, 40 people and 52 weeks. Two searches run at once and others wait.
- **Simplified:** people have equal output once they know the code. Holidays, part-time work and dependencies between projects are left out. Costs per late week are your estimate.
- **Tests:** the landing weeks were worked out by hand first, with the sums next to each case. Random portfolios check that no single move or pair beats the advice.
- **Not included:** sign-in, a link to a ticket system or HR data, and saving a decision.

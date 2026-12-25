# Team coverage for a Revit add-in team

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://addin-team-coverage-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-512BD4)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4)
![.NET 8](https://img.shields.io/badge/.NET-8-512BD4)

The manager of a team that builds Revit add-ins needs to know what stops if one person is
away: the installer, the licensing, or support for a Revit version. This screen shows who
can own each area, which releases that leaves exposed, and who is overloaded or overdue a
one-to-one.

**Live demo: [addin-team-coverage-demo.tanglement.dev](https://addin-team-coverage-demo.tanglement.dev)**

All people, releases and work are invented.

![Upcoming releases with their status, above the grid of who can own each area](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/addin-team-coverage/docs/main.webp)

## Try it

1. Press **Reset sample data**. Three areas have fewer than two owners and two of three releases read "At risk".
2. Set **Who is out this week?** to **Marek**. The installer release turns "Blocked", with no owner in for Installers.
3. In the **Installers** row press **Plan pairing**. It is refused, because Marek is already over a 32 hour week.
4. Under **People** press **Open** on Marek's row. Beside **Submittal system integration** press the button that reads "Move to Noor", then press **Plan pairing** again. The plan says Marek teaches Priya.
5. Under **Pairing plans** tick the three readiness checks. Installers now has two owners, and the release is back to "At risk": licensing still has one owner, and Marek is still out.

## What it does

| Part | What it does |
|---|---|
| Team coverage | Counts the gaps, gives each release a status with the reason, and shows each person's level per area |
| Plan pairing | Picks an owner to teach and a learner, and tracks three readiness checks |
| Open a person | Shows their development goal, their sole areas, their work and, where someone else who is in has the skill and the hours, a button to move a task |
| Log one-to-one | Marks the one-to-one as held today and saves the note, if you typed one. The input takes up to 300 characters |
| Reset sample data | Puts the starting team back |

## Why it is built this way

- **A release status is worked out from the team.** It is the worst status of the areas the release needs: blocked with no owner in, at risk with one. The limit: it knows only one absent person at a time, as picked on the page.
- **Planning a pairing does not close a gap.** The learner counts as an owner once all three readiness checks are ticked. The limit: the manager ticks them, and the app does not check that the work happened.
- **New plans and moves keep people within the week.** A pairing is refused if it would take the owner past 32 hours, and a learner or a task taker needs the spare hours too. The limit: this does not fix an existing overload, and the sample starts with Marek at 36 hours.
- **Work moves to someone who can already do it with review.** The person offered is in this week, has level 2 or 3 in the area and has room. Among those, the app picks the least loaded, and you cannot choose another.

![A pairing plan with its three readiness checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/addin-team-coverage/docs/after.webp)

Planning a pairing does not look at who is out, so a plan can name an owner who is away
this week.

## Architecture

```mermaid
flowchart LR
  B[Browser] <-->|Blazor Server connection| P[Home.razor page]
  P --> R[Board.cs rules]
  R --> M[(Sample data in server memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | C#, Blazor Server on .NET 8 |
| Rules | C# in `Board.cs` |
| Data | Sample data in memory, one board per page session |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK. Then open port 8080 on your machine; set `PORT` to use another port.

```bash
cd projects/addin-team-coverage
dotnet test tests/Coverage.Tests
dotnet run --project src/Coverage
```

## Technical details

- **Privacy:** there is no sign-in and no database. A logged note is held in the server's memory with your board. **Reset sample data** or a reload starts a new board.
- **Levels:** 1 is learning, 2 works with review, 3 owns it alone. An area needs two people at level 3, both in, to count as covered in a release status. The level grid's last column ignores who is out.
- **Hours:** a person's load is their committed tasks plus 4 hours for each open pairing they are in.
- **One-to-ones:** overdue after 14 days.
- **Tests:** they cover the blocked release, the refused pairing, the move followed by a pairing, who can take work, and logging a one-to-one.
- **Route:** `GET /health` answers with a status of ok.
- **Not included:** imports from HR or project tools, any connection to Revit, and saved history.

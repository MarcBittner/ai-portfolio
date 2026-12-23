# addin-team-coverage

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://addin-team-coverage-demo.tanglement.dev

![team coverage screen](docs/screenshot.png)

The manager of a team that builds Revit add-ins needs to know what stops if one person is away: the installer, the licensing, or support for a Revit version. This screen shows who can own each area, which releases that leaves exposed, and who is overloaded or overdue a one-to-one. It helps plan a pairing that fixes a gap without giving anyone more work than a week holds. All people and work are invented.

## Try it

1. Press **Reset sample data**. Three areas have only one owner and two of three releases read **At risk**.
2. Set **Who is out this week?** to **Marek**. The installer release turns **Blocked**: no owner in for Installers.
3. In the **Installers** row press **Plan pairing**. It is refused, because Marek is already over a 32 hour week.
4. Under **People** press **Open** on Marek's row. Beside **Submittal system integration** press **Move to Noor**, then press **Plan pairing** again. Marek teaches Priya.
5. Under **Pairing plans** tick all three readiness checks. Installers now has two owners and the release is back to **At risk**, not safe, because licensing still has one owner.

## Why it is built this way

- Release status is calculated from who owns each area and who is in. Nobody types it, so it cannot drift from the team.
- A learner counts as an owner only after all three readiness checks. Planning a pairing does not close a gap.
- Pairing and moving work are refused when they would push someone past the week, because a plan that overloads the only expert is not a plan.
- Work moves only to someone who can already do it with review.

## Technical details

- C# on .NET 8 with Blazor Server. The rules are plain C# in `src/Coverage/Board.cs`; the page is one Razor component.
- Data is held in memory for each visitor's session. A reload or **Reset sample data** starts again.
- Tests: xUnit on the status, pairing, work moving and one-to-one rules, run in CI.
- Not included: sign-in, a database, imports from HR or project tools, any connection to Revit.

```sh
docker build -t addin-team-coverage . && docker run -p 8080:8080 addin-team-coverage
```

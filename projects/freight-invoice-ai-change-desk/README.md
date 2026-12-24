# freight-invoice-ai-change-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://freight-invoice-ai-change-desk.demo.tanglement.ai

![AI draft of a fuel surcharge with two failing billing checks](docs/screenshot.png)

An AI coding tool can write a billing change in seconds and still get the money wrong, because it does not know the team's rules. This desk shows the rules as knowledge files, runs each draft against them, and refuses to approve a change that fails. The company, invoices and rules are invented. The three drafts were written in advance to stand in for AI output.

## Try it

1. On **WI-212 Add the 18% fuel surcharge**, press **Run checks**. Two of three checks fail and every sample invoice is billed wrongly. Press **Approve** and it is refused.
2. Press **Ask AI reviewer**. It answers within about a minute and says it was not given `billing-rules.md`. Tick **billing-rules.md**, ask again, and compare each finding with the line under it: the checks confirm it, or they do not.
3. Press **Corrected change**, then **Run checks**, then **Approve**. A verified fix appears under Knowledge files, and **Download SKILL.md** gives the ticked files as one instruction file for a coding tool.
4. Open **WI-215 Speed up the open invoices list** and press **Run checks**. The faster query would chase money that is not owed. Open **SQL sent to the database** to see why.
5. Open **WI-219 Tidy up the detention charge** and press **Run checks**. A "no behaviour change" refactor loses revenue. Press **Send back**.

## Why it is built this way

- Checks decide, not the model. A model can cite the wrong rule, so each finding is marked against a check that ran the code.
- Findings that cite a rule the model was never given are removed, and the screen says how many.
- The code on screen is the code that runs: each version is compiled into the app and its source is shown from the same file.
- Approval is enforced by the API. The page cannot approve a change with a failing check.

## Technical details

- C# and .NET 8 ASP.NET Core Web API with Entity Framework Core. Plain JavaScript page.
- The database is SQL Server when `BILLING_SQL` holds a connection string, and in-memory SQLite otherwise. The live site uses SQLite.
- xUnit tests run through the API twice in CI, on SQLite and on SQL Server 2022.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, or when it fails, the screen says so and the checks still work.
- Not included: sign-in, running code a visitor or model submits, stored procedures. Data resets on restart. Each visitor has their own decisions and fixes, kept by a cookie.

```sh
docker build -t freight-invoice-ai-change-desk . && docker run -p 8080:8080 freight-invoice-ai-change-desk
```

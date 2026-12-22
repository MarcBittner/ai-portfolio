# upfit-truck-inventory

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://upfit-truck-inventory-demo.tanglement.dev

![truck search results](docs/screenshot.png)

A fleet buyer needs a work truck that can carry a certain load with a certain body on it. The truck is a bare chassis from one company and a body fitted by another, so the dealer often cannot say what fits, what it will carry or when it will be ready. This demo keeps one record per truck and answers that. All data is invented.

## Try it

1. Press **Reset sample data**. Under **Find a truck**, leave **Body** at *Service body* and **Payload needed (lb)** at *4000*. You see four trucks: one ready now, one at the upfitter and two that can be built. Below, each other truck says why it does not match.
2. On the first row press **Two buyers at once**. One buyer gets the truck (201). The other is told someone got there first (409), and the truck leaves the list.
3. On another row press **Write listing**. A language model writes it, or a plain template is shown with the reason.
4. Open **Upfitter feed** and press **Upfitter finishes NL-5508**, **Send that message again**, **A late, older message** and **A body that does not fit**. The results read *Applied*, *Duplicate*, *Ignored* and *Rejected*.
5. Open **Agent change review** and press **Show more matches: allow 6 in. of cab-to-axle slack**. It is *Blocked*, and you see which signed-off answer changed and which trucks would be offered wrongly.

## Why it is built this way

- One SQL statement decides who gets a truck. It updates the row only if the version has not moved and nobody holds it, so two buyers cannot both win.
- Upfitter messages carry an id and an update number. A repeat changes nothing, an older one cannot overwrite a newer one, and a body that cannot fit is refused.
- Coding agents propose rule changes, so the rules have a gate: answers an upfitter signed off must stay the same before a person reads the code.
- The model only words the listing. Code rejects any number or claim that is not on the truck record.

## Technical details

- C# on .NET 8, ASP.NET Core Web API (versioned under `/api/v1`), SQL Server 2022 through Microsoft.Data.SqlClient with parameterised SQL and no ORM.
- React 18 and TypeScript, built with Vite, served by the same app.
- `IStore` has a SQL Server implementation (`SQLSERVER_CONNECTION`) and an in-memory one. The live copy runs in memory, because SQL Server needs more memory than the demo has. Visitors share the data and it resets on restart.
- Search results are cached in process and dropped on every write.
- `POST /mcp` offers two read-only Model Context Protocol tools, `find_trucks` and `check_fit`. Rules for coding agents are in [AGENTS.md](AGENTS.md).
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Tests: xUnit covers the fit rules, the review gate and the listing check. The API tests (race, repeated messages, cache, MCP) run twice in CI, in memory and against a real SQL Server.
- Not included: sign-in and roles, a distributed cache, a message queue, schema migrations.

```sh
docker build -t upfit-truck-inventory . && docker run -p 8080:8080 upfit-truck-inventory
```

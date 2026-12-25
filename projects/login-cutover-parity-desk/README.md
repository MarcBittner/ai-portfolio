# Homecare Login Cutover Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://login-cutover-parity-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4?logo=dotnet&logoColor=white)

A home care software company has to move agencies and health plans to a new sign-in system.
Get it wrong and a caregiver cannot clock in, or someone sees health records they should not.
This app moves one organization at a time, after both systems decide the same requests alike.

**Live demo: [login-cutover-parity-desk-demo.tanglement.dev](https://login-cutover-parity-desk-demo.tanglement.dev)**

All organizations, people and clients are invented.

![A blocked parity check listing who would lose or gain access](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/login-cutover-parity-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. The organizations show Old platform and "not checked".
2. On the Cedar Family Care row, press **Run parity check**. It turns "blocked": the coordinator would lose clock-in and gain export of health records.
3. Press **Draft mapping fix with AI**, then **Apply this mapping**. The screen says who wrote the fix. All 48 requests now match and the row shows "ready".
4. Press **Move to new login**. Under **Check one request** pick "Gina (caregiver), Cedar Family Care", "Clock in and out of a visit" and "J. Whitfield", then press **Check access**: Allowed. Tick **Use a token from the old platform** and check again: Denied. **Roll back** returns Cedar to the old system.
5. Press **Sign in as Ana**, **Refresh session**, then **Replay the first token**. That whole session is revoked.

## What it does

One page with these parts.

| Part | What it does |
|---|---|
| Who has moved | Each organization, the system it signs in through, its status and its buttons |
| Parity check | The requests the two systems would decide differently, with the reason, and a drafted fix |
| Check one request | Issues a signed token for a person and says whether the request is allowed |
| Stolen session test | Uses a refresh token twice to show the session being revoked |
| Change log | Parity runs, mapping changes, moves, rollbacks, sign-ins and revoked sessions |

## How the AI is kept honest

- **A model's draft is checked by code before it is offered.** The draft is shown as the model's only when the parity check finds no difference. If it still differs, or no endpoint is set, a built-in search tries instead and the screen says so. The limit: the check covers only the invented people, clients and four kinds of request.
- **The server holds a move until parity is clean.** It needs a parity run on the current mapping with no difference. The limit: clean means equal to the old system, including anything the old system gets wrong.
- **Parity compares decisions, not claim names.** It issues a token from each system and asks the same questions of both. The limit: the records service that decides is a part of this app.
- **The prompt holds role names and permissions.** No people or clients go into it. The limit: the caller's forwarded network address travels to the model endpoint in a header.

![A request checked with a token from the old platform and denied](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/login-cutover-parity-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[ASP.NET Core API]
  A --> D[Desk: state in memory]
  D --> I[Old and new token issuers]
  D --> P[Access rules]
  A --> R[Proposer]
  R -->|optional| M[Model endpoint]
  R --> D
```

## Stack

| Layer | Choice |
|---|---|
| API | C#, ASP.NET Core minimal API |
| Screen | A plain HTML and JavaScript page |
| Tokens | RS256 tokens, signed and validated with Microsoft.IdentityModel |
| AI | A model behind a chat completions endpoint, if one is set |
| Data | In memory |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK. Run these from `projects/login-cutover-parity-desk`, then open http://localhost:8080.

```bash
dotnet test tests/CutoverDesk.Api.Tests
ASPNETCORE_URLS=http://localhost:8080 dotnet run --project src/CutoverDesk.Api
```

To use a model, set `LLM_GATEWAY_URL` to the address of a chat completions service before the run command. Without it the built-in search is used.

## Technical details

- **Access rules:** the role must include the action. A staff member must be in the client's agency, and a caregiver or family member must be assigned to the client. Exporting health records needs multi-factor sign-in.
- **Planted payer fault:** a new-system payer token that carries no contract claim is read as having no filter. The parity check for Prairie Health Plan shows it.
- **Keys:** each issuer makes its own key at start and publishes the public part at `/legacy-login/.well-known/jwks.json` or `/new-login/.well-known/jwks.json`.
- **Sessions:** while the store still holds a refresh token, using it a second time revokes its session. A sign-in clears the store once it is large. The access check does not depend on these sessions.
- **State:** kept in memory and shared by all visitors. A restart or **Reset sample data** clears it.
- **Tests:** xUnit tests cover the planted faults, moving and rolling back, tokens across issuers, refresh reuse and model replies.
- **Not included:** an identity server product, OpenID Connect or SAML redirects, SCIM provisioning, real multi-factor prompts, a database.

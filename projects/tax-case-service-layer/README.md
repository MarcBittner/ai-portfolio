# Tax Case Service Layer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tax-case-service-layer-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4)](https://learn.microsoft.com/dotnet/csharp/)
[![ASP.NET Core on .NET 8](https://img.shields.io/badge/ASP.NET_Core-.NET_8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/apps/aspnet)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A tax help firm works its cases across a customer system, a phone system and an old case
system. Two people can overwrite each other, a call can be logged twice, and a case can move on
without a signed form. This app keeps those rules in one service and shows each answer.

**Live demo: [tax-case-service-layer-demo.tanglement.dev](https://tax-case-service-layer-demo.tanglement.dev)**

All clients, cases and staff are invented.

![The case queue, one case and the actions on it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tax-case-service-layer/docs/main.webp)

## Try it

1. Press **Reset sample data**. Case `CRM-1001` is open. Press **Advance stage**. The service answers 422, because no signed Form 2848 is on file.
2. Press **Record signed Form 2848**, then **Advance stage** again. The case moves to Investigation.
3. Press **Save with an old copy**. The service answers 412, because the case has changed since that copy.
4. Press **Send call event twice**. The first answer is 201 and the second is 200, marked as replayed. The case shows one phone call.
5. In **Acting as** choose the manager. Click `CRM-1001`, set **Notification service** to **fails twice** and press **Assign**. The message is delivered on the third attempt.

## What it does

| Part of the page | What it is for |
|---|---|
| Case queue | The cases this user may see, and a search by new or old case number |
| Case | Its facts, forms, stage, activities and the old system's data |
| What the API answered | Each request and the real answer |
| Notifications | Messages waiting, delivered or given up, with a button to send again |
| Audit trail | Who did what, including most refused steps |

## Why it is built this way

- **The service checks the stage rules, not the page.** A call that skips the page gets the same refusal, with each broken rule listed. The service believes the user who says that a form is signed. It does not see the form.
- **A save from an old copy is refused.** Case edits and assignments name the version they started from; notes and calls do not. Of six saves sent at once from one version, one went through. The person refused must reload and redo the change by hand.
- **A retried note or call is not added twice.** A note carries a key and a call carries its own number, so a retry gets the same activity number back. It adds only a "replayed" line to the audit trail. A second press of the note button makes a new key, and so a second note.
- **An assignment and its message are saved together.** Both are in one database transaction. After four failed attempts the message waits for a manager to send it again. The provider here is simulated, and nothing leaves the app.
- **Audit rows refuse edits and deletes.** Database triggers block both. Someone who can change the database itself can remove the triggers, and a demo reset clears the trail.

![The answers to a refused and an accepted step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tax-case-service-layer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[API under /api/v1]
  P[Phone events] --> A
  A --> R[Stage and role rules]
  A --> D[(SQLite: cases, notes, messages, audit)]
  A -->|up to 3 tries| L[Old case system, simulated]
  N[Notifier] -->|up to 4 tries| D
```

## Stack

| Layer | Choice |
|---|---|
| App | C#, ASP.NET Core minimal API on .NET 8 |
| Data | SQLite with plain SQL |
| Page | Static HTML and script |
| Tests | xUnit against the running API |

## Run it

Needs the .NET 8 SDK.

```bash
cd projects/tax-case-service-layer
dotnet test tests/CaseService.Tests
export ASPNETCORE_URLS=http://127.0.0.1:8080
dotnet run --project src/CaseService
```

Then open http://127.0.0.1:8080.

## Technical details

- **Privacy:** there is no real sign-in. The user is a name in the `X-User` header, so anyone can act as the manager. Visitors share the data.
- **Roles:** agents open their own cases, a manager opens each case and assigns it, and an auditor reads without changing.
- **Errors:** a refusal by the service's own checks has a code, a message and a trace id. A refused stage change also lists the broken rules. A malformed body or an unknown address gets an empty reply, with the trace id in a header.
- **Old system down:** the case still opens after three tries, without the old system's data.
- **Data:** the database file is made again at each start. When the audit trail passes 2,000 rows, the sample data is loaded afresh.
- **Tests:** they cover the rules, old versions, parallel retries, repeated calls, roles, the old system and messages that give up.
- **Not included:** sign-in, a real customer or phone system, a message broker and schema migrations. This is not tax advice.

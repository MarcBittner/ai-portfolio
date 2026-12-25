# College enrollment handoff desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://enrollment-handoff-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-239120)
![.NET 8](https://img.shields.io/badge/.NET-8-512BD4)
![Angular](https://img.shields.io/badge/Angular-DD0031)
![SQL Server](https://img.shields.io/badge/SQL_Server-CC2927)

A student admitted to an online college has to be passed from the admissions system to the
student records, course registration and learning platform. When one step fails, the student
cannot start class. This desk shows who is blocked and why, and replays the failed steps.

**Live demo: [enrollment-handoff-desk.demo.tanglement.ai](https://enrollment-handoff-desk.demo.tanglement.ai)**

The students, records and errors are invented. Visitors share one set of data.

![Blocked students grouped by the cause of the failure](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/enrollment-handoff-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. The red banner says 6 admitted students cannot enter class yet.
2. Click the name Priya Raman. The log under the table shows the student record step rejecting the program code `MED-CI-27`.
3. On the card **New program code has no match**, press **Replay** 3 students. The three stay blocked and the message says to apply the fix first.
4. Press **Add mapping MED-CI-27 to CURR-INSTR**, then **Replay** 3 students again. The banner drops to 3. Press **Replay this student** under Priya's log: 0 records are written.
5. Press **Draft advisor update with AI**. Then type in **Reason for the choice**, press **Record decision** and then **Show post-incident review**.

## What it does

| Part | What it does |
|---|---|
| Why they are stuck | Three causes of failure, each with its error, a fix where one exists, and a replay button |
| Trace one student | Each student's four steps and log |
| Advisor update | A short note to advisors, written by a model or from a template |
| Decision and review | A choice of three options, and a review that records the one chosen |

## How the AI is kept honest

- **The draft is checked for student names.** Code looks in the model's text for the name of each student who was blocked when the draft was asked for. It does not check the other facts in the note.
- **Some success claims are refused.** If students were blocked when the draft was asked for, a draft containing "resolved", "fixed", "all students have access" or "now have access" is rejected. Other wording, such as "solved", gets through.
- **A rejected draft is replaced by a template.** The screen says whether you are reading a model draft or the plain template, and gives the reason. The note is not sent to advisors.
- **Replaying a finished step does not record it again.** Each student and step is stored once. Replaying that student again skips the stored steps and adds a log line. The limit: the three outside systems and the fixes are simulated.

![The advisor note with the line that says how it was written](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/enrollment-handoff-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[Angular page] --> A[ASP.NET Core API]
  A --> D[Replay desk]
  D --> S[(Store: memory or SQL Server)]
  A --> C[Draft check]
  C -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| API | C# on ASP.NET Core minimal API |
| Web | Angular and TypeScript |
| Store | In memory, or SQL Server with the procedure `dbo.usp_complete_step` |
| Model | A gateway that serves `/v1/chat/completions` without a key, set by `LLM_GATEWAY_URL` |
| Tests | xUnit |

## Run it

You need the .NET 8 SDK and Node 22.

```sh
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/enrollment-handoff-desk/web
npm ci
npm run build
cd ..
dotnet test tests/HandoffDesk.Tests
dotnet run --project src/HandoffDesk.Api -- --webroot ../../web/dist/web/browser
```

Then open http://localhost:5000. Without `LLM_GATEWAY_URL` the note comes from the template.

## Technical details

**The data.** Eighteen admitted students for a term called Spring B, six of them blocked at the start. Two of the causes need a fix before a replay works. The third, a timeout, needs only the replay.

**Storage.** By default everything is kept in memory, only the latest 60 log lines per student, and a restart clears it. Set `HANDOFF_SQL` to a SQL Server connection string to keep it in tables. The procedure locks the student and step while it checks, so two replays do not both write it.

**Limits.** A decision needs one of the three options and a reason that is not blank. The model call is given 20 seconds. The review is built by code, not by a model.

**Privacy.** There is no sign-in, so do not type real names into the reason. With a gateway set, the template note is sent to it, with the names of the students still blocked.

**Not included.** Real admissions, records or learning platform connections, sending the note, and sign-in.

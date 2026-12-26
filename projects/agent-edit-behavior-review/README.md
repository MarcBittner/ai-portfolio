# See what a coding agent changed beyond the ticket

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-edit-behavior-review-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4)](https://learn.microsoft.com/dotnet/csharp/)
[![.NET 10](https://img.shields.io/badge/.NET-10-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/apps/aspnet)
[![xUnit](https://img.shields.io/badge/xUnit-2.9-512BD4)](https://xunit.net/)

A coding agent delivers a change to clinic software and its own tests are green. The engineer who
signs it off must still find what nobody asked for. This app runs the old and the new C# side by side,
shows where the results differ and which edit causes it, and turns each decision into a test.

**Live demo: [agent-edit-behavior-review-demo.tanglement.dev](https://agent-edit-behavior-review-demo.tanglement.dev)**

The tickets, rules and limits are invented. There is no patient data.

![Five differences behind seven green tests](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-edit-behavior-review/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The change **90-day refills** opens: 7 of 7 agent tests pass, yet results differ in 5 situations. The first: with no hematocrit value the old code waits for a lab and the agent's code ships.
2. Press **Use the suggestions**. Two differences are marked as asked for and three as not. Use **Asked for** or **Not asked for** to change one.
3. Press **Correct and test**. Edits 2 and 4 are taken out. The page says **Not ready yet**: one agent test expects a result you turned down.
4. Press **Drop that test**. The page says **Ready to merge**. Below are the new xUnit tests, run on all three versions, and the merge note.
5. Open **Refund when a plan is paused**. One edit there holds a wanted and an unwanted result, so the rule cannot split it. After **Correct and test**, move the new check below the `alreadyPaidOut` check in the box and press **Check this version**.

## What it does

| Part | What it does |
|---|---|
| Ticket | The request, next to the results of the agent's tests |
| Edits | Each edit, the results it changes, and how many agent tests would notice if it were gone |
| Corrected version | The agent's code without the edits you turned down, which you can edit |
| Tests on three versions | The agent's tests and the new ones on the old, the agent's and the corrected code |
| Merge note | What each edit changed, what was decided and what was checked |
| Brief for the agent | What to keep, what to undo and the tests to pass |
| Your own code | The same review for a rule you paste |

## How the AI is kept honest

Without `LLM_GATEWAY_URL` the suggestions come from a word match with the ticket and corrections from a fixed rule. The page says which one you see.

- **The differences are measured, not guessed.** Both versions are compiled and run on the same inputs, without a model. The limit: inputs are sampled, so a rare difference can be missed.
- **An edit is blamed by taking it out.** The app runs the agent's code again without that edit. If the result changes, the edit is behind it. The limit: edits that only compile together count as one.
- **"Asked for" needs a quote.** When a model suggests this, it must quote at least three words that are in the ticket. Otherwise the word match is used. You still decide.
- **A model's correction is run before you see it.** It must compile, pass the new tests and give the results you decided on. If not, the fixed rule takes over. The limit: the same sampled inputs.
- **Ready has conditions.** The corrected code must match your decisions on at least 1,000 inputs, and the remaining tests must pass. The limit: inputs where a hand-split edit meets another edit are counted in the note, not judged.

![The corrected version is checked and one agent test is wrong](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-edit-behavior-review/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[Page] --> A[ASP.NET Core API]
  A --> S[Split into edits]
  S --> C[Allow list and compiler]
  C --> W[Worker process: runs all versions]
  W --> A
  A -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | C#, .NET 10, ASP.NET Core with Razor Pages |
| Code analysis | `Microsoft.CodeAnalysis.CSharp`, the C# compiler as a library |
| Page | JavaScript without a framework |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | xUnit |
| Container | Docker |

## Run it

Needs the .NET 10 SDK.

```bash
cd projects/agent-edit-behavior-review
dotnet test tests/EditReview.Tests
PORT=8080 dotnet run --project src/EditReview
```

Then open http://localhost:8080.

## Technical details

- **Your own code:** one public method in one file that returns a result. It can take numbers, bool, string, dates, enums, records and lists of these. A database query cannot be compared.
- **Inputs:** values from the code, the tests and a fixed random seed. Lists get up to three items. A run stops after about 20,000 inputs or 12 seconds.
- **Safety:** code may only use the types on an allow list. It runs in a second process with a memory limit and 3 seconds per call.
- **Privacy:** pasted code is kept in memory for the last 16 changes and lost at a restart. A gateway receives the ticket, the code and a hash of the visitor's address. Text with what looks like an email address, phone number, social security number, date of birth or record number is not sent. Names are not recognised.
- **Not included:** sign-in, a link to a code host, and changes across several files.

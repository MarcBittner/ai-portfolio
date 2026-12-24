# Policy Dead Letter Replay

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://policy-dead-letter-replay-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4)](https://learn.microsoft.com/dotnet/csharp/)
[![.NET 8](https://img.shields.io/badge/.NET-8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)

When a carrier's system fails, new policies and changes pile up on the dead letter queue. Some
of them had already reached the carrier. Sending them all back can issue a policy twice, book the
wrong premium, or lose a message with no error. This app is for the developer who has to
clear that queue. It works out what may go back, in what order, and checks each step.

**Live demo: [policy-dead-letter-replay-demo.tanglement.dev](https://policy-dead-letter-replay-demo.tanglement.dev)**

All policies, programs and the carrier are invented.

![Thirteen dead letters with what the carrier and the ledger hold and the next step for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/policy-dead-letter-replay/docs/screenshot.png)

## Try it

1. Press **Send all back unchanged (on a copy)**. Of 13 messages, 2 end up right. Each message shows its own result: 6 are lost without an error, and 2 leave one more record at the carrier.
2. Set **Carrier API during the run** to **Times out on its second call** and press **Run the plan**. The run stops at step 3. The carrier had accepted that message before the timeout, so its next step changes to **Send again, ledger only**.
3. Set the carrier back to **Works** and press **Run the plan**. Five messages are left. A person has to look at them first.
4. Open `VH-1188`, transaction 2, an endorsement that arrived after a later one was booked. Press **Approve**. That adds a step to the plan, which books $440.
5. Open `HT-2077`, transaction 1. Its `annualPremium` is a text with a dollar sign. Change it to `7300` and press **Save and check again**. The message that waited behind it joins the plan. Press **Run the plan** once more. Two messages are left.

## What it does

| Part | What it does |
|---|---|
| Queue table | What the carrier has, what the ledger has, and one next step with the reason |
| Policy in the three systems | The numbered changes of one policy at the queue, the carrier and the ledger |
| Send all back unchanged | Runs the function on a copy and counts the damage |
| Run the plan | Sends one message, checks both systems, then removes the dead letter |
| Use your own messages | Loads your dead letters, carrier records and ledger as JSON |
| Log of this desk | The decisions and results so far |

## Why it is built this way

- **The function is a real Azure Functions class.** `ApplyPolicyTransaction` has the Service Bus trigger with sessions and settles through `ServiceBusMessageActions`. Here the web app calls it; a Functions host project is not included.
- **The queue in memory behaves like Service Bus where it matters here.** The same three tests run against it and against Microsoft's Service Bus emulator: ten deliveries, session order, and a reused message ID that disappears silently. CI runs the memory side only.
- **A dead letter goes only after a check.** After each resend the desk reads the carrier and the ledger again and compares them with its forecast. The first difference stops the run, and the original stays on the queue.
- **A late endorsement is priced, not replayed.** It is owed for the days until the next change took effect. For VH-1188 that is $10 a day for 44 days. A person approves the amount, and the approval lapses if the amount changes.
- **An idempotent function is not enough.** Tick **The function checks the carrier and the ledger before it writes**. Sending back adds no more double records, but the reused IDs, the late endorsement, the missing transaction and the old double record remain.

![A late endorsement in the three systems, waiting for approval of the amount](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/policy-dead-letter-replay/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[Desk API]
  A --> P[Planner]
  A --> R[Runner]
  R -->|new message ID| Q[Queue in memory]
  Q -->|trigger class| F[ApplyPolicyTransaction]
  F --> C[Carrier API, simulated]
  F --> L[Premium ledger]
  Q --> D[Dead letters] --> P
  C --> P
  L --> P
```

## Stack

| Layer | Choice |
|---|---|
| App | C#, .NET 8, ASP.NET Core minimal API |
| Messaging | `Azure.Messaging.ServiceBus` types and the Functions worker extension for Service Bus |
| Screen | HTML, CSS and JavaScript without a framework |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK.

```bash
cd projects/policy-dead-letter-replay
dotnet test tests/ReplayDesk.Tests
PORT=8080 dotnet run --project src/ReplayDesk
```

Then open http://localhost:8080. To run the queue tests against the emulator too, set `SERVICEBUS_EMULATOR` to its connection string.

## Technical details

- **Privacy:** each browser has its own desk in memory. Nothing is written to a file. A restart or **Reset sample data** drops it.
- **Two clicks, two tabs:** a change names the version of the plan it was made from. An older version gets 409 and the present plan.
- **Data:** the sample is made by running the function through two invented carrier failures, not typed in as results.
- **Premium:** pro rata over a term of 365 days, rounded to the cent. No taxes, fees or minimum premium.
- **Limits:** 200 dead letters per load, 60 desks at a time. The oldest unused desk goes first.
- **Not included:** sign-in, a connection to a live namespace, sending to a real carrier.

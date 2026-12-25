# Video encoding incident handover desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://encoding-incident-handover-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-ED8B00)

Video customers keep streaming after the engineers who own the encoder have gone home.
This desk helps the engineer still at work decide which problems to fix now and which to
hand to the other time zone, then writes the handover and lists what the next sprint should fix.

**Live demo: [encoding-incident-handover-desk.demo.tanglement.ai](https://encoding-incident-handover-desk.demo.tanglement.ai)**

The accounts and incidents are invented. Visitors share the incidents they add.

![The triage queue with one incident decided](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/encoding-incident-handover-desk/docs/main.webp)

## Try it

1. In **Triage queue**, click INC-2041 (a live event whose encoder crashes) and then INC-2043 (a customer storage permission). The first is escalated, the second is resolved unless a visitor has added the same error code under another account, and each shows its reasons and a reply to the customer.
2. Click INC-2042. In the sample incidents the same pixel format failure is on two accounts, and it is escalated as a product defect.
3. Open **Handover note** for the message the other time zone reads first.
4. Open **Field learnings** for the failure causes in ranked order, each with a sprint ticket and an acceptance check.
5. Open **Add your own incident**, type INPUT_NO_MOOV in **Error code**, press **Triage it**, and read the call.

## Screens

| Screen | What it does |
|---|---|
| Triage queue | The shift's incidents, each with a call of escalate, resolve or watch and its reasons |
| Handover note | A written note in three groups: needs an engineer, waiting on the customer or a re-check, closed |
| Field learnings | Failure causes ranked by score, each with a draft ticket |
| Add your own incident | A form that triages a new incident and adds it to the queue |

## Why it is built this way

- **The calls come from written rules.** No model is used, and each call lists its reasons. The limit: the table of known causes holds six error codes.
- **A product fault goes to the engineers.** A cause marked product side is escalated whatever the account size. The call trusts the error code on the incident, so a wrong code gives a wrong call.
- **An unknown code depends on the account.** An enterprise account is escalated. A smaller one is marked watch while job details are collected.
- **A customer mistake can still be escalated.** That happens when viewers are affected and the incident has been open 30 minutes or more, or when a known settings or plan limit cause shows on two accounts. A broken source file is left out of the second rule. Accounts are matched on the code alone.
- **The note reuses the queue's decisions.** It groups them by status first, so an incident waiting on the customer sits in that group even when its call is escalate.

![The handover note for the other time zone](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/encoding-incident-handover-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One web page] --> S[Java HTTP server]
  S --> T[Triage rules]
  S --> R[Handover and ranking]
  R --> T
  S --> M[(Incidents in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Java 21 |
| Server | The JDK's built in `com.sun.net.httpserver` |
| Page | One HTML file with its script inline |
| Libraries | None beyond the JDK |
| Tests | A plain Java test class |

## Run it

The project is built and tested with JDK 21.

```sh
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/encoding-incident-handover-desk
bash ci.sh
mkdir -p out
javac -d out $(find src/main/java -name '*.java')
cp -r src/main/resources/static out/static
java -cp out desk.Server
```

Then open http://localhost:8080. `ci.sh` compiles the code and runs the test class.

## Technical details

**Severity.** P1 is an enterprise account with viewers affected. P2 is one of those two, and P3 is neither.

**Ranking.** Each incident counts 3 for an enterprise account, 2 for growth and 1 for starter, doubled when viewers were affected. The counts for one error code are added up.

**Data.** The sample incidents are fixed in the code. Incidents you add are kept in memory, at most 20, and a restart clears them. Soon after the list is full, new ids start to repeat.

**Privacy and limits.** There is no sign-in and other visitors can see what you add, so do not enter real details. The form reads at most 8,192 bytes, and the account and message text are shortened.

**Not included.** A real ticket system, sending the note anywhere, and a connection to an encoder.

# Identity threat desk for a disconnected network

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://enclave-identity-threat-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-ED8B00)](https://openjdk.org/projects/jdk/21/)
[![Gradle](https://img.shields.io/badge/Gradle-02303A?logo=gradle&logoColor=white)](https://gradle.org/)

A security team on a network with no outside connection cannot send its sign-in records to a
cloud service. This desk runs inside. It spots a guessed password, a stolen session or an AI agent
doing more than it was asked to, lets the team cut that account off, and logs what was done.

**Live demo: [enclave-identity-threat-desk-demo.tanglement.dev](https://enclave-identity-threat-desk-demo.tanglement.dev)**

All accounts, machines and events are invented.

![Threat desk with five active identity threats](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/enclave-identity-threat-desk/docs/main.webp)

## Try it

1. Press **Reset**. **Active threats** shows five open cards, each with its evidence.
2. Press **Suspend account** on the "Credential guessing" card, **Revoke sessions** on "Stolen session", **Remove role and suspend** on "Privilege escalation", and **Revoke sessions and hold new hosts** on "Lateral movement". Leave the AI agent alone.
3. Press **Play next 10 minutes**. In **Event timeline**, four new events are denied. The AI agent exports cases again, and that is allowed.
4. Under **Audit log**, press **Verify chain**: the 8 entries match their hashes. Press **Test with a tampered copy**: the chain is broken at entry 1.
5. Press **Reset**. Set **Failed sign-ins before success** to 7 and press **Apply rules**. The "Credential guessing" card goes, because that account failed only 6 times.

## What it does

| Part | What it does |
|---|---|
| Active threats | Open findings with their evidence and one matching response |
| Event timeline | Sign-ins, session use, role grants and agent calls, allowed or denied |
| Detection rules | Two thresholds, applied again to the events already seen |
| Posture: standing risk | Accounts with a risky mix of roles, no smart card, or a high-level role left unused |
| Audit log | Responses, denials and rule changes, chained by hash |
| Replay at volume | 100,000 made-up events on one thread, then on several, compared |

## Why it is built this way

- **Detection is rules with evidence, not a model.** Five fixed rules cover guessing, session reuse, self-granted roles, host hopping and agents outside their delegation. An analyst can check each finding by hand. Each kind is raised once per account until a reset, so a second burst of guessing adds no new card.
- **A response changes what happens next.** A suspended account, a revoked session or a hold on new hosts turns the next matching event into a denial. Without a response the same events are allowed. The hold is blunt: it refuses new sign-ins from that account on known machines too.
- **More threads do not change the answer.** Events of one account go to the same thread, so they stay in order. The replay checks the findings against a run on one thread. Its events are mostly routine sign-ins, so it exercises the guessing rule and little else.
- **An edited audit entry shows up offline.** The hash of each entry is worked out from its own number, time and text plus the hash of the entry before it. Someone who rewrites the whole log from the start, or drops the last entries, is not caught. That needs the latest hash kept elsewhere.
- **Little to carry in.** The server needs Java and no added libraries, and the page loads nothing from outside. Building it and running the tests still needs Gradle and JUnit.

![Denied events after the responses, with the audit log below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/enclave-identity-threat-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  E[Sample events] --> K[Desk]
  K --> D[One Detector per account]
  R[Rules: two thresholds] --> D
  D --> F[Findings]
  F -->|response| K
  K --> T[Timeline: allowed or denied]
  K --> A[Hash-chained AuditLog]
  I[Directory] --> P[Posture check]
  V[Replay events] --> L[Pipeline: one lane per thread] --> D2[Detectors]
```

`Desk.java` holds the shared state. `Server.java` serves the page and the `/api/` routes.

## Stack

| Layer | Choice |
|---|---|
| Server | Java 21 with the JDK's own HTTP server and virtual threads |
| Screen | Plain HTML, CSS and `app.js` |
| Storage | In memory |
| Build | Gradle |
| Tests | JUnit |

## Run it

Needs Java 21 and Gradle 8. Run from this folder, then open http://localhost:8080.

```sh
gradle test
gradle run
```

Or with Docker:

```sh
docker build -t identity-threat-desk .
docker run -p 8080:8080 identity-threat-desk
```

## Technical details

- **Privacy:** no real accounts. The desk makes no outbound calls.
- **Limits:** visitors share one desk, and a restart or **Reset** brings the sample morning back. **Remove role and suspend** suspends the account, but the sample role list stays as it was.
- **Tests:** 8 tests cover the five findings, thresholds, denials, threads, posture, tampering and the HTTP routes.
- **Not included:** sign-in, saved data, connectors for real logs, and any security accreditation.

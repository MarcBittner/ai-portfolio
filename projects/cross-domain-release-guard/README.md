# Cross-Domain Release Guard

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cross-domain-release-guard-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-007396)](https://dev.java/)
[![Spring Boot 3.3](https://img.shields.io/badge/Spring_Boot-3.3-6DB33F?logo=springboot&logoColor=white)](https://spring.io/projects/spring-boot)
[![H2](https://img.shields.io/badge/H2-in--memory-0000BB)](https://www.h2database.com/)

Some organisations check each file before it leaves a restricted network. When a good file is
held by mistake, support staff must find out why and fix the rule without letting a bad file
out. This app shows each decision, traces its cause, and tests a new rule before it goes live.

**Live demo: [cross-domain-release-guard-demo.tanglement.dev](https://cross-domain-release-guard-demo.tanglement.dev)**

All files, markings and rules here are invented.

![The transfer queue with one released file and three held files](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cross-domain-release-guard/docs/main.webp)

## Try it

1. Press **Reset sample data**. One file is released and three are held, each with its reason.
2. On the row for `fuel-state-77.json` press **Trace**. The Content stage failed: the blocked term SOURCE was found inside the word "resources".
3. In **Blocked terms** leave only `CODEWORD`, then press **Promote policy**. It is refused, because 2 acceptance scenarios fail.
4. Put `SOURCE` and a comma back in front of it, set **Match** to **Whole words only** and press **Run acceptance tests**. All 9 scenarios pass. Press **Promote policy**.
5. Press **Replay** on the held fuel file. It is now released.

## What it does

| Part of the page | What it is for |
|---|---|
| Transfers | Released, held and duplicate files, each with a reason and a trace of its checks |
| Change the rule | Edit the blocked terms and how they match, test the draft, then promote it |
| Send your own file | Submit a file, or fill in a harmful sample first and see which check holds it |
| Performance check | Runs 5,000 files through the checks and reports the time per file |

## Why it is built this way

- **Checks stop at the first failure.** The order is size, type, structure, content, so a program labelled XML is held before the XML parser sees it. The type check only looks at how the text starts and at control characters. A harmful file written as plain text passes that stage.
- **A rule that fails a scenario is refused.** The server runs nine scenarios on the draft, and seven of them are files that must stay held. The gate is only as good as those nine: a draft that drops CODEWORD is accepted, because no scenario covers that term.
- **Changing the text of an audit entry breaks the chain.** Each entry holds the hash of the one before, and the page says whether the chain is whole. The hashes use no key, so someone who edits an entry and works out the later hashes again is not noticed. Nor is cutting off the newest entries, because no copy of the last hash is kept elsewhere.
- **An identical file is released once.** A second copy is marked as a duplicate, even under another file name. The match is on type, marking and exact text, so one extra space makes it a new file.
- **Blocked terms are plain text matches.** Upper and lower case are treated the same. Writing S-O-U-R-C-E with dashes gets through.

![The trace of a held file, stage by stage](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cross-domain-release-guard/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[REST API]
  A --> D[Desk]
  D --> G[Guard: size, type, structure, content]
  D --> S[Acceptance scenarios]
  S --> G
  D --> H[(H2: transfers and hashed audit entries)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Java 21, Spring Boot 3.3.5 |
| Data | Spring Data JPA on an H2 database in memory |
| Page | One static HTML page with its own script |
| Tests | JUnit and Spring MockMvc |

## Run it

Needs JDK 21 and Gradle 8.

```bash
cd projects/cross-domain-release-guard
gradle test bootJar
java -jar build/libs/app.jar
```

Then open http://localhost:8080. Set `PORT` to use another port.

## Technical details

- **Privacy:** there is no sign-in. Visitors share one queue and one policy, and anyone can read or reset them. Do not paste real files.
- **Limits:** a file may be at most 8,000 bytes, and an unbroken encoded run of more than 120 characters is held. The queue takes 200 transfers until a reset. A policy change can touch only the blocked terms and the match setting.
- **XML and JSON:** XML with a DOCTYPE is refused, so it cannot pull in a local file. JSON with a repeated key is refused.
- **Data:** kept in memory and lost on restart. The app is written for one running instance.
- **Tests:** they cover the checks, the scenarios, the promote and replay path, duplicates, an edited audit entry and a time bound over 5,000 files.
- **Not included:** sign-in, virus scanning, binary file formats, a message queue and a lasting database. A real guard would also run as separate processes on each side of the boundary.

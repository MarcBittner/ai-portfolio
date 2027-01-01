# Who gains or loses rights when sign-in moves to tokens

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ldap-to-token-rights-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-ED8B00?logo=openjdk&logoColor=white)](https://openjdk.org/)
[![Gradle](https://img.shields.io/badge/Gradle-02303A?logo=gradle&logoColor=white)](https://gradle.org/)
[![H2](https://img.shields.io/badge/H2-database-1021a8)](https://www.h2database.com/)
[![JavaParser](https://img.shields.io/badge/JavaParser-3.26-555)](https://javaparser.org/)

A team must move an old claims program from directory sign-in (LDAP) to tokens, which are signed digital passes. Nobody may gain or lose rights on the way. This app maps what the change touches, then tries every account on both versions.

**Live demo: [ldap-to-token-rights-check.demo.tanglement.ai](https://ldap-to-token-rights-check.demo.tanglement.ai)**

The program, its directory, accounts and claim are all made up.

![The map of the claims program beside the sign-in change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ldap-to-token-rights-check/docs/screenshot.png)

## Try it

1. Read **What the change touches**. The **Nightly job** is marked **missing from the list the team was given**. Press any file and line number to see the source.
2. Press **Run before and after**. It says **Release stopped: 1 of 117 answers differs**. The East-office adjuster could approve 10,000.00 before and now cannot.
3. Under **Groups written into each token**, pick **Listed groups and the groups reached through them** and run again. All 117 answers are the same and all 6 bad tokens are refused.
4. Pick **Reached groups, with the 10K and 50K approval groups merged** and run. Four answers differ because people gained rights.
5. Under **Change to make**, pick **Newer database driver**. The map and the pieces of work change. The run button says why it is off.

## What it does

| Part | What it does |
|---|---|
| Map | Each request and job, the tables it reads and writes, and the lines that decide sign-in and permission |
| Not read | What the reader cannot follow, such as a table name set while running, left for a person |
| The work, in order | Pieces with files, what comes first, risk, a finish check and a sentence on what to watch |
| Before and after | Every account, action and money limit, on both versions. Press a square for both answers |
| Skills | Four files in `skills/`: input, steps, failures and the proving test |

## How the AI is kept honest

- **The map never comes from a model.** JavaParser resolves each call in the source. JSqlParser takes table names from the SQL. Routes and jobs come from XML.
- **A sentence needs a real line.** A "Watch" sentence is shown only if the parser recorded its file and line. That does not prove it is right.
- **The page says who wrote them.** They are recorded answers of a Claude model, from the saved prompts in `src/main/resources/notes/`. With `LLM_GATEWAY_URL` set, a live model is asked, and rules write them if it does not answer.
- **Pass or stop is decided by running code.** The old version signs in to an UnboundID directory in memory. The new one checks signed tokens with Nimbus: type, issuer, audience, expiry and one fixed algorithm.

![One lost approval with both answers and the line that decided it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ldap-to-token-rights-check/docs/detail.png)

No Okta account is used: a small token issuer inside the program stands in for it.

## Who runs it this way

- [Characterization testing](https://michaelfeathers.silvrback.com/characterization-testing): record what old code actually does before changing it.
- [OpenRewrite](https://docs.openrewrite.org/): Java migrations done as repeatable recipes. This app does not run it and rewrites nothing.
- [RFC 9068](https://www.rfc-editor.org/rfc/rfc9068): how an access token carries groups, and what the server must check.
- [RFC 7643](https://www.rfc-editor.org/rfc/rfc7643): a user's groups include those reached through nested groups.
- [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662): asking the issuer what is still active. Here it asks about the account.

## Architecture

```mermaid
flowchart LR
  B[Page] --> S[Server]
  S --> M[MapReader: JavaParser, JSqlParser, XML]
  S --> C[Comparison]
  C --> O[Old build] --> L[(UnboundID directory)]
  C --> N[New build] --> I[Issuer and Nimbus]
  O --> H[(H2)]
  N --> H
  S --> T[Notes: recorded, live or rules]
```

## Stack

| Layer | Choice |
|---|---|
| App and server | Java 21, the JDK's HTTP server, Jackson |
| Code reading | JavaParser with its symbol solver, JSqlParser |
| Sign-in | UnboundID LDAP SDK, Nimbus JOSE + JWT |
| Data | H2 in memory, new for each run |
| Page | Plain HTML, CSS and JavaScript |
| Tests | JUnit 5 |
| Container | Docker, a trimmed Java runtime on `python:3.11-slim` |

## Run it

Needs JDK 21 and Gradle 8.14.

```bash
cd projects/ldap-to-token-rights-check
gradle test installDist
java -cp "build/install/ldap-to-token-rights-check/lib/*" app.Server
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** nothing a visitor does is stored.
- **Limits:** the run compares status and message, not the rows written. The map has only been tried on this program.
- **Data:** `claims-app/` is the old program. The new build is the same sources with one file, `Security.java`, replaced from `claims-upgrade/`.
- **Tests:** lost and gained rights, bad tokens, a removed account, and a source edit that moves the map.
- **Assumptions:** rights are decided by group names and payment limits, as in the sample.
- **Left out:** uploading your own code, a real Okta connection, .NET, and running the database driver change.
- **Main choice:** run both versions and compare answers. The option not taken was comparing the permission rules by reading them, which misses nested groups.
- **At ten times the size:** cache the map and run the comparison as a background job.
- **People's data:** none here. A real run reads a staff directory, which is personal data, so it belongs inside the owner's own network and rules.

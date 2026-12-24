# Will the release ship what three teams promised?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pod-release-commitments-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-ED8B00)](https://openjdk.org/projects/jdk/21/)
[![Spring Boot 3.5](https://img.shields.io/badge/Spring_Boot-3.5-6DB33F?logo=springboot&logoColor=white)](https://spring.io/projects/spring-boot)
[![H2](https://img.shields.io/badge/H2-1021FF)](https://www.h2database.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

An engineering manager has promised a release, and AI agents now write much of the code. Changes
arrive faster than people can check them. This page shows which promises will make the date, which
changes may not ship yet, and who on the team is overloaded.

**Live demo: [pod-release-commitments-demo.tanglement.dev](https://pod-release-commitments-demo.tanglement.dev)**

The software, teams, people and history are invented.

![Release board with the odds, the held changes and the commitments](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pod-release-commitments/docs/main.webp)

## Try it

1. Press **Start over**. The first card reads 8%, the chance that everything in scope ships on time. The second reads 5 changes held.
2. Press **Indirect rate pools**. The first change was written by an agent, and the card names the person who ran it. Choose that person under **Reviewer** and press **Sign off**. It is refused.
3. Under **Team health**, find someone marked Senior who has not reviewed this change. Choose that person and press **Sign off**. The change reads **Ready to release**, and the reviewer's count goes up by one.
4. Press **Move out of release** in the row of **Cost report export**, then in the row of **Saved pipeline views**. The chance rises to 91%.
5. Press **Move out of release** in the row of **Timesheet correction audit trail**. It is refused, because other work waits on it. Then press **Write release update** to get a note you can send.

## What it does

| Part | What it does |
|---|---|
| Release cards | Chance of the full release, changes held, people who need their manager |
| Commitments | Each promise with its odds, likely week, held changes and what it waits on |
| Changes | Who wrote it, who reviewed it, and what still holds it |
| Team health | Reviews this week, days since the last one-on-one, night pages |
| Release update | A text with the odds, held changes, moved work and team notes |

## Why it is built this way

No language model runs in this app. It is the gate that people and agents pass through.

- **The odds come from past pace, not from a typed date.** The page plays the release 4000 times, drawing each week from the team's last eight weeks of finished work. Waiting on another team is included. It assumes the coming weeks look like those eight, so a holiday or a new hire is not seen.
- **Risky changes need two reviewers.** Changes that post money or touch the labor audit trail need two, others need one. The person who ran the agent is refused, and so is anyone not marked senior. There is no sign-in: you pick the reviewer from a list, so the app cannot tell who is pressing the button.
- **A sign-off does not clear failing tests or forbidden access.** If an agent used access it was not given, the work has to be redone. The demo has no way to redo it, so such a change stays held.
- **The release update repeats the board.** Code puts it together from the same numbers you see. It is as right as the data behind it, and the app does not send it.

![The changes in one commitment, with who wrote and reviewed each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pod-release-commitments/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[React page] -->|X-Workspace header| A[Api]
  A --> D[Desk]
  D --> G[Gate: holds and refusals]
  D --> F[Forecast: 4000 trials]
  D --> H[(H2 in memory)]
  D --> U[Release update text]
```

`Gate.java` and `Forecast.java` are plain Java without Spring, so they can be read on their own.

## Stack

| Layer | Choice |
|---|---|
| Server | Java 21, Spring Boot 3.5, Spring JDBC |
| Database | H2 in memory, filled from `data.sql` |
| Screen | React 18, TypeScript, Vite |
| Tests | JUnit and Vitest |

## Run it

Needs Docker. For the tests, also Java 21, Gradle and Node.js. Run from this folder, then open http://localhost:8080.

```sh
docker build -t pod-release-commitments .
docker run --rm -p 8080:8080 pod-release-commitments
```

The tests:

```sh
gradle test
cd web
npm ci
npm test
```

## Technical details

- **Privacy:** no accounts. The page keeps a random id in the browser's local storage, and your decisions are stored under it.
- **Limits:** a restart clears the decisions. The random numbers start from a fixed seed, so the same board gives the same odds.
- **Likely done:** the week by which 85% of the trials have finished that promise.
- **Tests:** 6 JUnit tests cover the gate, the refusals, the dependencies and the forecast. A Vitest test covers the wording of the odds.
- **Not included:** sign-in, a link to a code host or issue tracker, editing teams or promises.

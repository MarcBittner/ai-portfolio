# Hire or build replay

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hire-or-build-replay-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Ruby](https://img.shields.io/badge/Ruby-CC342D?logo=ruby&logoColor=white)](https://www.ruby-lang.org/)
[![Rails 8.1](https://img.shields.io/badge/Rails-8.1-D30001?logo=rubyonrails&logoColor=white)](https://rubyonrails.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A team lead asks for one more person. Somebody asks back: would a tool do the same job?
This app answers from the team's own closed cases. It replays the tool on them, shows where it
differs from the person, and counts the hours that come back.

**Live demo: [hire-or-build-replay-demo.tanglement.dev](https://hire-or-build-replay-demo.tanglement.dev)**

The newsletter company, its teams and all cases are invented.

![The request, the hours that are missing and the open decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hire-or-build-replay/docs/screenshot.png)

## Try it

1. The page opens on **Customer support**, 11.2 hours short a week. Press **Replay the refund tool on weeks 1 to 6**. The tool did something else than the person in 94 of 871 cases.
2. Press **Turn on every stop that catches something**. The 94 becomes 0, and 156 more cases go to a person.
3. Press **Open weeks 7 and 8**. These weeks were kept aside. A kind of case that no earlier week had shows up, and 3 answers differ. The decision is now to hold the role and let a person approve each refund.
4. Press **The plan changed after the charge** next to one of the 3 cases. The page says **No longer a test.**, because you changed the rule after seeing the answers.
5. Press **Ad operations** and replay. Here the answer is to open the role: the tool gives back 3.9 of 14.6 missing hours at best.

## What it does

| Part | What it does |
|---|---|
| Where the hours go | Hours by kind of work, with the query behind the table |
| When should it stop and hand the case to a person? | Switches for the stops, each with the cases it catches and the right answers it gives up |
| Take the decision with you | A note with the load, the replay, the decision and when to switch the tool off |
| Change the numbers | People, growth, accepted error rate, both costs |
| Try one new case | A message of your own, read and decided under the current rule |
| Use your own log | A pasted or opened CSV file goes through the same replay |

## How the AI is kept honest

- **The replay uses no model.** Rules decide the past cases, so the same log gives the same numbers. A model only reads the message under **Try one new case**, if connected.
- **A model can add caution, not remove it.** It is asked whether a message wants something beyond the usual request. A yes from the word rule stands whatever the model says. It only counts while that stop is on.
- **Its evidence is checked.** When the model says yes it must quote the message. A quote that is not in the message, or an answer in another form, is thrown out.
- **A clean test is not called perfect.** When the kept weeks are opened, the page shows how high the true error rate could still be, from an exact binomial limit at 95%. The tool may act alone only when that limit is within the rate you accept. The limit assumes that next month's cases look like the ones tested.
- **The kept weeks count once.** The page remembers the rule they were opened with. Change it and the test is marked as used, until you reset. The page's address holds that memory, so it guards against mistakes, not cheating.

![Weeks 7 and 8 opened, with three cases the tool got different](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hire-or-build-replay/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|rule, numbers, own log| R[Rails API]
  R --> E[Replay and verdict]
  E --> S[(SQLite sample log, read-only)]
  R -->|one message| M[Model behind LLM_GATEWAY_URL]
  M --> C[Quote check] --> R
```

## Stack

| Layer | Choice |
|---|---|
| Server | Ruby, Rails 8.1, Puma |
| Page | TypeScript, React 19, Tailwind CSS, Vite |
| Data | SQLite, one query for the load |
| Tests | Minitest for the rules and the API, Vitest for the page's address and labels |

## Run it

Needs Docker.

```bash
docker build -t hire-or-build-replay .
docker run -p 8080:8080 hire-or-build-replay
```

Open port 8080. Set `LLM_GATEWAY_URL` in the container to connect a model. `LLM_API_KEY` and `LLM_MODEL` are optional. If it is slow or busy, the word rule answers.

## Technical details

- **Hours:** a case the tool gets right gives back the minutes a person logged for it. Acting alone, a difference costs the minutes to fix it. With approval, each case costs the minutes to look at it.
- **Privacy:** a log you send goes into a temporary table that is dropped after the answer. Messages, facts and logs are filtered from the request log. A message under **Try one new case** goes to the model if one is connected.
- **Limits of a log:** 1 MB, 10,000 rows, 60 weeks. Sent logs are worked on one at a time.
- **State:** the rule and the numbers live in the page's address. A reload drops your own log.
- **Assumption:** the person's answer counts as right. Where the two differ, read the case before you blame the tool.
- **Not included:** sign-in, connections to a help desk or billing system, and the live refund itself.

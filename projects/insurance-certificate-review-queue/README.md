# Insurance Certificate Review Queue

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://insurance-certificate-review-queue-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)
[![MongoDB](https://img.shields.io/badge/MongoDB-47A248?logo=mongodb&logoColor=white)](https://www.mongodb.com/)

Before a contractor starts work, someone has to read the insurance certificate their broker
sent and decide whether it is good enough. This app checks each certificate against the
customer's requirements, puts the soonest job first, and writes the list of corrections.

**Live demo: [insurance-certificate-review-queue-demo.tanglement.dev](https://insurance-certificate-review-queue-demo.tanglement.dev)**

All customers, vendors, brokers and certificates are invented.

![The review queue, soonest job first, with the automatic check for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/insurance-certificate-review-queue/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **With problems**. The list shows only certificates that fail a check, soonest start date first.
2. Press **Review** on the first row. Each requirement stands next to what the certificate says, marked **Pass** or **Fail**.
3. Leave **Reason or note** empty and press **Approve**. The app refuses and asks for the reason for the exception.
4. Press **Return to broker**. A numbered correction request appears, with one line for each thing to fix. It is not sent.
5. Under **How fast the queue loads**, press **Measure**. The table compares how many documents the database reads with and without its index: about 6,000 against the few that are waiting.

## What it does

| Part | What it does |
|---|---|
| Customer | Switches between two customers with different rules, and lists what each requires |
| Queue | Counts what is waiting, and filters by `All waiting`, `With problems`, `Passing` and `Decided by you` |
| Review | Compares one certificate with the rules, takes the decision and keeps its history |
| Correction request | Turns the failed checks into numbered lines for the broker |
| How fast the queue loads | Runs the queue query with and without the index, and counts the vendor lookups |

## Why it is built this way

- **The checks are fixed rules.** The rules compare the holder's name, each limit and end date, and two endorsements. The same result fills the table and the correction request. The limit: names must match letter for letter, so a harmless spelling difference fails too.
- **An exception needs a written reason.** The server refuses to approve a failing certificate without one, and stores the reason in the history. The limit: it checks for ten characters, not for a good reason.
- **Two reviewers do not overwrite each other.** A decision names the version the reviewer saw. The first one is saved, and the second is told that someone else already decided. The limit: a decision is final in the app. The reset button takes it back for everyone, and so does a restart.
- **The waiting list does not read the archive.** An index leads the database to the waiting certificates, and their vendors load in one query. The limit: the filter `Decided by you` does read all past certificates of the customer. A list shows at most 50.

![A returned certificate with the numbered correction request and its history](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/insurance-certificate-review-queue/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|GraphQL| H[Node HTTP server]
  H --> R[Certificate rules]
  H --> D[Decision with version check]
  D --> R
  D --> M[(MongoDB)]
  H -->|index and batched lookups| M
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, bundled with esbuild |
| API | GraphQL with `graphql` and `dataloader`, on Node's own HTTP server |
| Data | MongoDB through the `mongodb` driver |
| Tests | Node's test runner against a real database |

The app uses no AI model.

## Run it

Needs Node 22.18 or newer and Docker for the database. The app and its tests empty and refill their own databases on that server, so do not point them at one you care about.

```bash
docker run -d --name certificate-mongo -p 127.0.0.1:27017:27017 mongo:7
npm ci
npm test
npm run typecheck
npm run build:web   # builds the page
npm start           # http://localhost:8080
```

Set `MONGO_URL` to use another database server.

## Technical details

- **Data:** 6,000 past certificates and 48 waiting ones, from a fixed seed, with dates set around today. They are loaded again at each start.
- **Privacy:** there is no login, and visitors share the data. A reason you write can be read by others until the next reset or restart. "Decided by you" shows the decisions of all visitors.
- **Customers kept apart:** a certificate is looked up by its id and its customer together, so asking for it under the other customer finds nothing. This is not access control, since a visitor can pick either customer.
- **Limits:** a request can hold at most 16,000 characters. More than three top-level fields are refused, but fields inside a GraphQL fragment are not counted, so one call can still repeat the reset many times.
- **Dates:** a policy that ends on the start date passes. The check looks at the first day of work, not the whole job.
- **Tests:** 13 tests cover the rules at their edges, both customers, exception reasons, two reviewers at once, the index and the request limit.
- **Not included:** sign-in, reading certificate files, and sending email.

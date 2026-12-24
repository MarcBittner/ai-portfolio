# Internal App Release Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://internal-app-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Postgres](https://img.shields.io/badge/Postgres-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

Teams now build small internal apps with AI tools, and some of those apps handle pay or bank data.
Somebody has to check them before they go live. This app audits the code, explains each problem in
plain words, and lets a version ship only after a second person signs it off.

**Live demo: [internal-app-release-desk-demo.tanglement.dev](https://internal-app-release-desk-demo.tanglement.dev)**

All apps, people, keys and security notices are invented.

![An app with five blocking findings, each with a plain explanation and a fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/internal-app-release-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. The first app in the **Release queue** needs fixes. Press **Deploy**: it is refused, with 5 blocking findings open.
2. Press the **Apply fix to** buttons until the app is waiting for sign-off. Under **Sign off as**, choose the person who built it and press **Sign off**. That is refused. Choose a reviewer from Information Systems and it works.
3. Add a space to a file and press **Save and re-audit**. The sign-off no longer counts, and **Deploy** is refused. Sign off again and deploy. The audit log shows an unused secret being removed.
4. Open **Live apps** and press **Run weekly scan**. A clean app gets a critical finding, due in 7 days.
5. Open **Check a file** and press **Run audit** on the sample, or paste your own code.

## What it does

| Tab | What it does |
|---|---|
| Release queue | Findings, fixes, sign-off and deploy for each app |
| Live apps | Secrets held, open findings and their due dates |
| Ask | Answers questions about blocked apps, late fixes and secrets |
| Check a file | Audits one pasted file |

## How the AI is kept honest

- **A model can pick a lookup, not write the answer.** It may name one of four lookups, and code writes the answer from the records. Limit: it can pick the wrong one. Asked about the payroll key, a stand-in model chose blocked apps, and the page answered that question instead.
- **The audit is rules, not a model.** It reads the syntax tree of TypeScript files, text patterns in SQL and `package.json` as data. Most findings name a file and line, missing tests and README do not. Limit: it misses things. A route written as an arrow function, SQL joined with plus signs, and a sign-in check behind a false condition all came back with no findings.
- **A builder cannot sign off their own app.** The server refuses it. Limit: there is no sign-in, and the reviewer is picked from a list.
- **A change after sign-off cancels it.** The sign-off holds a hash of the files, and one added space is enough. Limit: security notices are not part of the hash. A new notice is found by the audit at deploy.
- **Deploy takes away secrets the code does not read.** Limit: it looks for `process.env` names in the `api/` files. A key read in another way is taken away too.

![A deploy refused while five blocking findings are open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/internal-app-release-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> S[Node server]
  S --> A[Audit rules]
  S --> W[Sign-off and deploy rules]
  A --> W
  W --> D[(PostgreSQL: apps, notices, audit log)]
  S --> Q[Question router]
  Q -.->|if configured| M[Model endpoint]
  Q --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22, `node:http` |
| Audit | The TypeScript compiler, used as a parser |
| Data | PostgreSQL through `pg` |
| Page | React 18, built with Vite |
| Model | An optional one, at the address in `LLM_GATEWAY_URL` |
| Tests | The test runner built into Node, through `tsx` |

## Run it

Needs Node 22 and an empty PostgreSQL database. The tests put the sample data back in the database they are given.

```bash
cd projects/internal-app-release-desk
npm ci
export DATABASE_URL=postgres://postgres@127.0.0.1:5432/postgres
npm run typecheck
npm test
npm run build
npm start   # http://localhost:8080
```

## Technical details

- **Privacy:** visitors share one database. A pasted file is audited and not stored. With a model configured, the question goes to it.
- **Audit log:** a database trigger refuses updates and deletes. **Reset sample data** still empties the table.
- **Due dates:** 7 days for critical, 30 for high, 90 for medium and 180 for low, counted from the day a finding is first seen.
- **Packages:** a short list stands in for the package registry. A real package outside it is reported as one that does not exist.
- **Deploy:** it records a version and its secrets. No server is changed.
- **Tests:** 10 tests cover the findings, look-alikes, sign-off, secrets, the scan and the question router. Those that need the database are skipped without `DATABASE_URL`.
- **Not included:** sign-in, a real build or release pipeline, and a real feed of security notices.

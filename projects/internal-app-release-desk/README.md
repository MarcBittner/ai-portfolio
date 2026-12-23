# internal-app-release-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://internal-app-release-desk-demo.tanglement.dev

![release queue with audit findings](docs/screenshot.png)

People outside engineering now build their own work tools with AI coding agents. The tools help, and they often leave the door open: no sign-in check, a password in the code, a database anyone can read. This desk is the one route to production. Each app is audited, explained to its builder in plain words, signed off by a person and only then deployed. All apps, people and notices are invented.

## Try it

1. Press **Reset sample data**. **Creator Payout Tracker** shows **Needs fixes (5)**. Press **Deploy** and it is refused.
2. Press **Apply fix to db/schema.sql**, then the **Apply fix to** button for **api/payouts.ts**, **components/Admin.tsx** and **package.json**. The app moves to **Waiting for sign-off**.
3. Set **Sign off as** to **Jess (producer)** and press **Sign off**: builders cannot approve their own work. Choose **Priya (Information Systems)**, press **Sign off**, then **Deploy**. The audit log shows that an unused secret was removed.
4. Open **Live apps** and press **Run weekly scan**. A new notice puts a critical finding with a fix date on **Clip Naming Tool**. **Call Sheet Mailer** is already overdue.
5. Open **Ask** and press **Who can read the payroll key?** The answer names the app, and the line under it says what looked it up.

## Why it is built this way

- A sign-off is tied to a fingerprint of the exact files. Change one character and it no longer counts.
- At deploy an app gets only the secrets its code reads, whatever it asked for.
- Every finding says what could happen in words the builder can act on, not only a rule name.
- The language model only chooses one of four read-only lookups. It cannot approve or deploy, and the answer is written from the records. Without a model, keyword rules choose.

## Technical details

- TypeScript throughout: Node 22 HTTP server, React 18 built with Vite, PostgreSQL 15 through `pg` with parameterised SQL.
- The audit reads code with the TypeScript compiler's syntax tree (sign-in checks, owner checks, queries built from strings, keys in code or in the browser, `select("*")`), pattern checks on SQL, and a package list. Pasted or edited code is read, never run.
- The audit log is append only: a database trigger refuses updates and deletes.
- One Docker image that starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart and visitors share it.
- Tests: audit rules, sign-off and deploy rules, and the API against a real PostgreSQL, run in CI.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint.
- Not included: sign-in (the reviewer is picked from a list), a real code host or deployment platform, a live package registry or advisory feed. The rules catch common shapes and miss others.

```sh
docker build -t internal-app-release-desk . && docker run -p 8080:8080 internal-app-release-desk
```

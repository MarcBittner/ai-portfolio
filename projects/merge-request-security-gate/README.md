# Merge Request Security Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://merge-request-security-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Ruby](https://img.shields.io/badge/Ruby-CC342D?logo=ruby&logoColor=white)
![Ruby on Rails](https://img.shields.io/badge/Rails-CC0000?logo=rubyonrails&logoColor=white)
![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)
![Vue](https://img.shields.io/badge/Vue-4FC08D?logo=vuedotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)

A software team wants to know one thing before a change goes to `main`: is it safe to merge?
This app shows test results, the security findings the change brings in and the sign-offs on
one screen, and refuses the merge until they are in order.

**Live demo: [merge-request-security-gate-demo.tanglement.dev](https://merge-request-security-gate-demo.tanglement.dev)**

The project, people and code are invented.

![A merge request blocked by a new finding and missing approvals](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/merge-request-security-gate/docs/main.webp)

## Try it

1. Press **Reset sample data**, reload the page, then press **Merge** on !41. It is refused and names three unmet rules.
2. Press **Explain with AI** on the SQL injection finding. You get a short explanation and a line saying who wrote it.
3. Set **Act as** to **Developer** and press **Push a fix**. The commit changes, the finding goes away and one approval is missing.
4. Set **Act as** to **Maintainer**, press **Approve**, then **Merge**. The request shows "Merged".
5. Open !44 and set **Act as** to **Security engineer**. Type a reason of at least 20 letters in **Reason for dismissal** on the API key finding, then press **Dismiss finding**.

## What it does

One page. Above the request are **Act as** and **Reset sample data**.

| Part | What it does |
|---|---|
| Request list | Sample merge requests with their state |
| Rules | Pipeline, new serious findings and the approvals needed, with push, approve and merge buttons while the request is open |
| Pipeline | Six jobs in three stages |
| Findings | What an open request brings in, and old findings already on `main` |
| Activity | Recent actions on this request |

## How the AI is kept honest

- **Code checks the model's explanation.** It must stay within 700 characters and avoid listed phrases that play the finding down or propose a fix. Otherwise the scanner's own advice is shown and labelled. The limit: the same meaning in other words would pass.
- **A finding already on `main` does not block.** Each finding has a fingerprint, and known ones are listed apart. The limit: the findings are sample data, since no scanner runs.
- **An approval belongs to a commit.** A new push leaves it behind, and a change sent with an old commit is refused. The limit: asking for an explanation names no commit.
- **The server checks the rules when you merge.** The row is locked while it checks. The limit: the role comes from the page and is trusted, so anyone can act as maintainer.

![A finding dismissed by the security engineer with a written reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/merge-request-security-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Vue page] --> G[GraphQL API in Rails]
  G --> R[Gate rules]
  R --> D[(PostgreSQL)]
  G --> E[Explainer and checks]
  E -->|optional| M[Model endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| API | Ruby on Rails, the `graphql` gem |
| Database | PostgreSQL |
| Screen | Vue and TypeScript, built with Vite |
| Tests | Rails tests, Vitest, and `vue-tsc` type checking |

## Run it

Needs Ruby 3.3, a local PostgreSQL you may create databases in, and Node. Run these from `projects/merge-request-security-gate`.

```bash
bundle install
createdb merge_gate
bin/rails db:schema:load
bin/rails test
bin/rails db:seed
bin/rails server -p 8080
```

In a second terminal, from the same folder, then open http://localhost:5173.

```bash
cd web && npm ci && npx vite
```

## Technical details

- **Who may act:** a maintainer merges, a security engineer dismisses findings, and the developer pushes. A maintainer or security engineer may approve.
- **Security approval:** asked for when the branch brings in a high or critical finding, even once it is dismissed, while the request is open.
- **Model:** set `LLM_GATEWAY_URL` to the base address of a chat completions service; the app adds `/v1/chat/completions` and sends no key or model name. Without it the scanner's advice is shown.
- **Data:** each container start reloads the sample data, also into a database named by `DATABASE_URL`, and erases this app's data there. Visitors share it.
- **Tests:** Rails tests cover the gate rules, and the list, merge and approve calls of the GraphQL API, against PostgreSQL. Vitest covers the view logic.
- **Not included:** sign-in, real Git repositories, real pipelines and real scanners.

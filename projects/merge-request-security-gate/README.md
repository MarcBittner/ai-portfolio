# merge-request-security-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://merge-request-security-gate-demo.tanglement.dev

![a merge request blocked by a new SQL injection finding and two missing approvals](docs/screenshot.png)

A software team wants to know one thing before a change goes to `main`: is it safe to merge? This demo puts the test results, the security findings the change introduces and the required sign-offs on one screen, and refuses the merge until they are in order. The project, people and code are invented.

## Try it

1. Press **Reset sample data**, then **Merge** on *!41 Add CSV export for invoices*. It is refused and names the three unmet rules.
2. Press **Explain with AI** on the SQL injection finding. After a few seconds you get a short explanation and a line saying who wrote it.
3. Set **Act as** to *Developer* and press **Push a fix**. The commit changes, the finding goes away and only the approval is missing.
4. Set **Act as** to *Maintainer*, press **Approve**, then **Merge**. The request shows *Merged*.
5. Open *!44 Add a sandbox payment provider*. Set **Act as** to *Security engineer*, type a reason of 20 characters or more in **Reason for dismissal** on the API key finding, and press **Dismiss finding**.

## Why it is built this way

- Only findings that are new to the branch block it. A high finding already on `main` is listed but does not stop unrelated work.
- Approvals belong to a commit. A new push clears them, and an action taken on an old commit is refused.
- The server enforces every rule inside a locked transaction. The buttons are not the control.
- A language model may explain the risk, and code checks it: it must name the file, must not play the finding down and must not propose its own fix, because the reviewed fix is already on screen. Otherwise you get the scanner's own advice, labelled as such.

## Technical details

- Ruby on Rails 8.1 with a GraphQL API (`graphql-ruby`) on PostgreSQL.
- Vue 3 and TypeScript, built with Vite.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: Rails tests for the gate rules and the GraphQL API against a real PostgreSQL, Vitest for the view logic, type checking with `vue-tsc`. All run in CI.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint.
- Not included: sign-in (the role selector stands in for it), real Git repositories and scanners. Pipeline results and findings are sample data.

```sh
docker build -t merge-request-security-gate . && docker run -p 8080:8080 merge-request-security-gate
```

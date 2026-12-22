# platform-review-coaching-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://platform-review-coaching-desk-demo.tanglement.dev

![a blocked infrastructure change with the two risky lines marked](docs/screenshot.png)

The lead of a platform team behind a donation service has to hold one standard across risky changes, explain each call so the engineer can act on it, and spend the next quarter on what keeps breaking. This demo reviews changes against a written standard, drafts the feedback and ranks the roadmap. All changes, engineers and numbers are invented.

## Try it
1. **PR-412** opens a database port to the internet and turns off deletion protection. The verdict is **Block**, with both lines marked.
2. Under the first finding open the line ending **asks for an exception** and press **Grant waiver**. It is refused: a security rule is never waived.
3. In **2. Coaching note**, press **Try a vague note**, then **Send note**. It is refused because it judges the person and names no line. Nothing is ever sent.
4. Press **PR-418** (pipeline), **PR-425** (a database migration that breaks a rolling release) and **PR-433** (approved).
5. Scroll to **3. Platform health and next quarter** for signals against targets and a roadmap ranked from incidents and review findings.

## Why it is built this way
- A standard is defensible only if it is written down and applied the same way to everyone, so the rules are code with tests.
- Every exception needs a reason, an owner and an expiry, so it cannot become permanent unnoticed.
- Feedback is checked before it goes out: it must name the open lines and must not judge the person.

## Technical details
- TypeScript API on Node's HTTP server, React front end built with Vite. No model.
- `standard.ts` holds the rules, `review.ts` findings, waivers and note checks, `health.ts` signals and roadmap scoring.
- The server keeps no state. Waivers live in the browser tab and are checked again on every request.
- Tests: rule coverage, waiver rules, note checks and the API, run in CI.
- Not included: a real repository or cloud connection, and a plan parser. The checks are line patterns over added lines.

```sh
docker build -t platform-review-coaching-desk . && docker run -p 8080:8080 platform-review-coaching-desk
```

# green-status-evidence-check

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://green-status-evidence-check-demo.tanglement.dev

![main screen](docs/screenshot.png)

An engineering leader with several product teams hears "green" every Monday and finds out too late that a school date will be missed. This demo checks each team's report against its tickets, releases and defects, finds the smallest scope cut that still makes the date, and writes the note that asks for a decision. All teams, records and dates are invented.

## Try it

1. Press **Reset sample data**, then **Check Assessment**. The team says green. The **Records say** column says **Will miss**, and the claim table shows why: 81% of tickets are closed but only 48% of the points.
2. Press **Apply the smallest cut**. The district comparison report and its export are deferred. The status turns **On track**.
3. Press **Platform moves its date to 22 February 2027**. The same plan now says **Will miss**.
4. Press **Apply the smallest cut** again. Adaptive question selection is replaced by a fixed-form test for opening week, which does not wait on Platform. The district comparison report comes back, and only its export stays deferred. **On track** again.
5. Press **Write escalation note** to get the dates, the cuts and the decision needed. Then try **Defer** on **Screen reader support in the test player**: it is refused.

## Why it is built this way

- The status is calculated from records. A percentage of tickets hides that the large work is left, so both counts are shown.
- The date is a range from 4,000 simulated runs of the last 8 weeks, not one average. "On track" needs 85 runs in 100.
- The cut search tries every allowed combination and keeps the one that loses the least value. Accessibility and student privacy work can never be cut.
- A language model may word the note. Code rejects it if it drops a cut or adds a date or number, and shows the rule-based note instead.

## Technical details

- TypeScript on Node 22 with no server framework. React 18 built with Vite. Everything is held in memory.
- `src/forecast.ts` simulates the work, `src/plan.ts` holds the cut rules, `src/review.ts` checks the claims, `src/note.ts` writes and checks the note.
- Tests (Vitest) cover the verdicts, refused cuts, the platform slip and recovery, the note check, the model fallback and the API.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. `LLM_GATEWAY_KEY` and `LLM_MODEL` are optional. Without the URL the note is rule-based.
- The simulation is simple: one pool of capacity per team, items worked in list order. Value points are invented.
- Not included: sign-in, links to a real ticket or release system, saved history.

```sh
docker build -t green-status-evidence-check . && docker run -p 8080:8080 green-status-evidence-check
```

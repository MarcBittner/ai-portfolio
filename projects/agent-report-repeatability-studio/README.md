# agent-report-repeatability-studio

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://agent-repeat-studio-demo.tanglement.dev

![report workspace screen](docs/screenshot.png)

Ask an AI workspace for the same report twice and you get two different answers, and one of them may be wrong. This workspace has four agents build the report, shows each handoff, publishes only when checks pass, and turns your feedback into a rule the next run must meet. The sales data is invented.

## Try it

1. Keep the goal **Summarize Q3 revenue by region** and seed **1**, then press **Run agents**. The checker rejects the first draft (a wrong figure and a missing region), the writer repairs it, and the report is published.
2. Press any underlined figure in the report. Its cell in the table lights up.
3. Press **Run eval suite**. It says **Ship**: 98% of runs publish with the repair loop, against a bar of 90%.
4. Under **Feedback** choose **Show the change vs Q2 on every line** and press **Remember this**. Press **Run agents** again: the report now carries the change on each line.
5. Press **Run eval suite** again. It now says **Hold**: 83%. The new rule is not met often enough to ship.

## Why it is built this way

- The order of the agents, the retry limit and the stop condition are code, not a model deciding. A run can be read, replayed and tested.
- Only the writer is a model. Totals are computed, because a figure should not depend on wording.
- The checker is plain code and sends its findings back to the writer. A model judging a model would add a second source of variation.
- Feedback is a short list of rules you can see and delete, not hidden memory. Each rule becomes a check and joins the eval suite, so a preference that the writer cannot meet shows up before release.

## Technical details

- TypeScript throughout: React 18 front end built with Vite, Node and Express API, agent events streamed as server-sent events.
- The default writer is simulated: seeded, so a seed replays exactly, with deliberate mistakes at fixed rates. The eval figures above measure the loop against those mistakes, not any real model.
- `LLM_BASE_URL`, `LLM_MODEL` and `LLM_API_KEY` point the writer at an OpenAI-compatible endpoint for single runs. Repeat runs and the eval suite stay simulated. If the endpoint fails, the run says so and uses the simulated writer.
- Tests (Vitest, run in CI): totals against the source rows, each check, the repair bound, replay by seed, the live adapter with a stand-in endpoint, the gate and the API.
- Not included: sign-in, saved history (rules live in memory and reset on restart), free-text goals.

```sh
docker build -t agent-report-studio . && docker run -p 8080:8080 agent-report-studio
```

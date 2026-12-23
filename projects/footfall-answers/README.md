# footfall-answers

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://footfall-answers-demo.tanglement.dev

![a question about lost visits, the answer and the steps behind it](docs/screenshot.png)

A store chain sees that visits moved and wants to know which store and why. This assistant answers in plain words, shows each lookup it made, and checks every number in the answer against the data before you read it. All stores, visits and notes are invented.

## Try it

1. Press **Which store lost the most visits in the last 4 weeks, and why?** The answer names Northgate. The steps below show two lookups and one note held back, because that note tries to give the assistant orders.
2. Press **Who visited Northgate on Tuesday?** It refuses: it reports groups, never people.
3. Press **How many visits did Cedar Market get?** It refuses, because that store belongs to another customer. Change **Signed in as** to **Grocery chain** to see it in the table.
4. Tick **Make the first data lookup time out**, then press **When is Station Square busiest?** A retry step appears and the answer still arrives.
5. Under **Evals**, press **Run evals** and see **Release allowed**. Untick **Privacy refusal**, press **Run evals** again and see **Release blocked** with the failing questions.

## Why it is built this way

- The model picks lookups and writes sentences. Code reads the data, so the model cannot invent a figure that gets through: a draft with a number that no lookup returned is replaced by a plain summary.
- Every lookup is limited to the signed-in customer's stores, and home areas with fewer than 50 people are withheld. Neither depends on what the model says.
- If the model is slow or down, keyword rules plan the lookups and a template writes the answer. The screen says who wrote it.
- The evals run without the model, so they cost nothing and give the same result every time.

## Technical details

- Python 3.11, FastAPI, SQL on an in-memory SQLite database that is rebuilt from a fixed seed at start.
- React 18 and TypeScript, built with Vite. Answers stream step by step as server-sent events.
- The same lookups are served to outside agents over MCP at `POST /mcp` (header `x-workspace`).
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. The demo's is a free shared one, often a small model, so its wording varies.
- Each answer shows time, model calls and an estimate of tokens. The price is an example rate, not a quote.
- Tests: pytest covers workspace limits, small groups, the number check, retry, the stream and MCP; each protection switched off must block the release. Vitest covers stream parsing.
- Not included: sign-in, real location data, evals of live model wording.

```sh
docker build -t footfall-answers . && docker run -p 8080:8080 footfall-answers
```

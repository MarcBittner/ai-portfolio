# saas-ai-release-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://saas-ai-release-desk-demo.tanglement.dev

![release desk screen](docs/screenshot.png)

A company with several software products wants AI features in all of them. Its AI leader has to decide which features are safe to ship to customers, which model each one uses, and whether the bill fits the budget. This desk tests each feature, blocks the ones that fail, and writes the update for the executive team. All customers, figures and model answers are invented.

## Try it

1. Press **Reset sample data**. Under **Roadmap across products** you see five AI features and why some are blocked.
2. Press **Claim file summary**. With the small model, 3 of 5 checks fail. The test cases show one answer that uses another customer's claim.
3. Set **Model** to *Mid-size model* and press **Run release gate**. All five checks pass.
4. Set **Requests per month** to 500000 and run the gate again: the cost goes over budget. Set it back to 120000 and run it.
5. Press **Approve release**, then **Write executive update**. The feature is now *Live* and the update says so.

## Why it is built this way

- A release needs accuracy, customer data isolation, no invented figures, speed and cost all at once, so a cheap model cannot win on price alone.
- The API runs the gate again before releasing. The greyed-out button is only a convenience.
- The checks are plain code, not a second model, so the same answer always gets the same result and the reason can be shown.
- Other AI tools can read the roadmap and run the gate, but cannot release anything.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), plain JavaScript front end with no build step.
- `POST /mcp` is a small read-only Model Context Protocol server over JSON-RPC with two tools.
- Each model tier's answers are recorded sample data with planted faults. Nothing calls a live model. Prices and response times are invented.
- Accuracy means the answer contains the required facts, leaks no other customer's record and adds no unsupported figure.
- One Docker image. State is in memory, shared by visitors and reset on restart.
- Tests: pytest covers the gate, the refused release, budget limits, bad input and the MCP calls. CI also runs ruff.
- Not included: sign-in, storing results, grading free-form wording.

```sh
docker build -t saas-ai-release-desk . && docker run -p 8080:8080 saas-ai-release-desk
```

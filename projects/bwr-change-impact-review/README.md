# bwr-change-impact-review

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://bwr-change-impact-review-demo.tanglement.dev

![change package review screen](docs/screenshot.png)

An engineer modernizing the controls of a boiling water reactor has to know what a proposed change does to the automatic shutdown system, not just how it looks on the drawing. This demo reviews a change package against the requirements, tries every single equipment failure, and lists what must be tested again. The plant data is invented.

## Try it

1. Open the page. **CP-101** is selected and the banner reads **Return the package: 3 requirements not met.** The response is too slow and the operator's manual reset is gone.
2. Set **Input filter (ms)** to `5` and **Half scram reset** to **Operator resets**. The banner now says the requirements are met and a written 10 CFR 50.59 evaluation is still needed.
3. Press **CP-102**. Under **Single-failure analysis**, one failed input card now defeats the shutdown.
4. In the **Input card** column, set channel A2 to **Card A2** and channel B2 to **Card B2**. The banner reads **Requirements are met and the change screens out.** No two channels share a card any more.
5. Press **Download review record** for a Markdown file of the findings.

## Why it is built this way

- Findings are calculated from the design, not written per package, so an edited design is reviewed the same way.
- Single failures are tried one by one through the trip logic, in both directions: failing to shut down and shutting down for no reason.
- A requirement whose design inputs changed is marked **verify again** even when it is still met.
- The licensing screen only suggests answers. The determination stays with the engineer.

## Technical details

- Python 3.11 and FastAPI (`/docs`), with one static page of plain HTML and JavaScript. No database; nothing is stored.
- `model.py` holds the requirements, the one-out-of-two-taken-twice logic, the failure analysis and the screening questions.
- Tests cover the trip logic for all sixteen channel states, each change package, the shared card and shared supply failures, and the API.
- Not included: a full FMEA with failure rates, common cause failure analysis, more than one trip parameter, sign-in.

```sh
docker build -t bwr-change-impact-review . && docker run -p 8080:8080 bwr-change-impact-review
```

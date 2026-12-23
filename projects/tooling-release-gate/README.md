# tooling-release-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://tooling-release-gate-demo.tanglement.dev

![tooling release screen](docs/screenshot.png)

A product developer has a second prototype of a handheld massager and a date to cut the moulds. It is too heavy, too loud, hard to hold for small hands, and the head can work loose. This screen shows what each design change does to weight, cost, test results and risk, and refuses to release tooling until the changes are retested. The product, parts, testers and results are invented.

## Try it

1. Read the red box, **Not ready: 7 open items**. It lists each failed requirement and each open failure mode.
2. Under **Design changes** tick **Smaller battery pack**. **Mass** passes at 877 g, but **Run time, one charge** fails at 105 min. Untick it.
3. Tick the other five changes. Four tiles (noise, grip, head seating, drops) now read **Predicted, not tested**, and the box still says **Not ready: 5 open items**.
4. Press **Record retest results**. The box turns to **Ready to release tooling**.
5. Press **Write factory change record** for numbered instructions with a pass rule for each change. Press **Reset** to start again.

## Why it is built this way

- A predicted result never counts as a pass. Tooling is expensive to change, so only a retest closes a change.
- Weight and cost are added up from the bill of materials, so the totals cannot disagree with the parts.
- A severe failure mode stays open however rarely it is expected, until a fix is verified.
- The factory record is written from the same data as the screen, and says **DO NOT CUT TOOLING** while anything is open.

## Technical details

- Python 3.11 and FastAPI (`/docs`), with plain HTML, CSS and JavaScript and no build step.
- The server keeps no state. The browser sends the ticked and retested changes and gets the whole review back, so visitors do not affect each other.
- Tests: pytest covers the baseline, predicted against retested results, the battery and cost trade-offs, the record status and the API errors. CI also runs ruff.
- Not included: sign-in, saving, editing the sample product, or any prediction model. The effect of each change is fixed sample data.

```sh
docker build -t tooling-release-gate . && docker run -p 8080:8080 tooling-release-gate
```

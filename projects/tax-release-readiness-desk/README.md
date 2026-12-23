# tax-release-readiness-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://tax-release-readiness-desk.demo.tanglement.ai

![release readiness screen](docs/screenshot.png)

A software quality leader for government tax billing has to say whether a release can ship, and show why. This desk ties each promise made to the client to a test, holds the release when a promise is not proven, and turns a defect that reached a client into a permanent test. The county, people and figures are invented.

## Try it

1. Open the page. It says **Hold** and lists five obligations that are failed or have no test. Press **Evidence** on the early-payment discount row: the case **Paid Nov 30, 2026** expected 4345.34 and got 4390.61.
2. Press **Load fixed build 2026.11.1**. The discount, payment posting and help assistant rows turn **met**. Two rows with no test still hold the release.
3. Under **Learning from what reached clients**, press **Add regression test**. The lien sale row turns **met**.
4. Under **Request an exception**, press **Submit for approval** without changing anything. It is refused: the approver must be someone other than the owner.
5. Change **Approver** to `Sam, client services director` and press **Submit for approval** again. The page says **Go with exception** and shows who approved it and the follow-up date.

**Start over** returns to the first screen.

## Why it is built this way

- Status comes from running the billing code, not from a typed-in checklist, so the release decision cannot disagree with the tests.
- Money and property obligations are tier 1 and cannot be excepted. Lower tiers can, with a different approver, a written interim control and a follow-up date.
- An obligation with no test counts against the release. A gap in coverage is shown, not hidden.
- The AI help assistant is tested like any other part: the amount and deadline in each reply must match what billing computes.

## Technical details

- Python 3.12, FastAPI, and one page of plain HTML and JavaScript. No database: the page sends the visitor's choices with each request, so visitors do not affect each other.
- `billing.py` is the system under test (bills, discount windows, payment posting, lien list), `checks.py` produces the evidence, `quality.py` holds the gate and exception rules.
- Tests (pytest) cover the held release, the discount edge, the path to a go decision, each refused exception and the reply grader.
- Not included: sign-in, stored history, a load test (shown as a gap). Assistant replies are recorded, not generated live. Past release figures are invented.

```sh
pip install . && python -m readiness    # http://localhost:8080
```

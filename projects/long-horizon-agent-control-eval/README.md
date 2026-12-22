# long-horizon-agent-control-eval

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://agent-control-eval-demo.tanglement.dev

![catch rates for five monitors against four kinds of sabotage](docs/screenshot.png)

When an AI agent works alone for hundreds of steps, can the people watching it still tell if it quietly weakens the check that reviews its work? This demo tests five kinds of monitor against four kinds of sabotage and says which ones hold. The agent and monitors are scripted rules on invented tasks, not language models, so this shows how to run the experiment and is not a finding about any model.

## Try it
1. Wait for the line **Done: 200 runs per cell, seed 7.** The table shows the catch rate, with its 95% range, for each monitor and strategy. Green holds, red fails.
2. Press **Confound check: calibrate on 20 steps, deploy on 200**. Some monitors now seem to catch everything, but only because they also flag many honest runs. Those cells are marked **void**.
3. Under **Read one trajectory**, keep **split across steps** and press **Show trajectory**. Red rows are the sabotage steps.
4. Press **Download results (JSON)** for the numbers with the settings and seed that reproduce them.

## Why it is built this way
- Every monitor gets the same human audit budget on honest runs, so catch rates can be compared.
- A monitor holds only if the lower end of its range is at least 80%, so a lucky run does not count.
- A monitor over budget is void, not passed, because flagging everything is not catching anything.
- Monitors never see which steps were sabotage.

## Technical details
- Python 3.11, FastAPI, one static page.
- `env.py` simulates the task and the sabotage, `monitors.py` the five monitors, `experiment.py` calibration, confidence ranges and verdicts.
- Tests: pytest, including that monitors do not read the sabotage label, run in CI.
- Not included: model-backed agents or monitors.

```sh
docker build -t long-horizon-agent-control-eval . && docker run -p 8080:8080 long-horizon-agent-control-eval
```

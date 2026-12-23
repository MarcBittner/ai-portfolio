# drone-radar-field-test-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://drone-radar-field-test-desk-demo.tanglement.dev

![requirements, radar comparison and flight test results for one radar](docs/screenshot.png)

A team that protects vehicles from small drones has to pick a radar and then prove it sees a drone early enough to act. This demo turns what operators say into testable requirements, compares three radars against them, and checks the chosen one against flight test results. The radars, requirements and flights are all invented.

## Try it

1. Read **2. Trade study**. Radar A passes all five requirements on paper.
2. Read the table under **3. Flight test of Radar A**. The open field is **Verified**, but the treeline and crossing flights are **Failed**, and **Findings for engineering** says who has to act.
3. In section 1, set **Warning time (s)** to 180 and press **Update requirements**. The trade study now says no candidate meets all five.
4. Set **Warning time (s)** back to 60 and press **Update requirements**. In **Flight log**, change `open,3000,60,57` to `open,3000,5,5` and press **Analyse flights**. Five hits out of five reads **Not enough data**, not a pass.
5. Press **Restore sample log**, then open **Model export (SysML v2 style text)** to see the requirements and the flights that test them.

## Why it is built this way

- The required range is calculated from drone speed, warning time and keep-out distance, so a change in what the operator needs moves the trade study and the test verdicts together.
- A result is **Verified** only when the whole 90% confidence interval is at or above 80%. A few lucky passes cannot close a requirement.
- Range is judged only on distances actually flown at or beyond the requirement. The model is never used to fill in a pass.
- The flights are used to fit how much signal is really lost in each setting. "9 dB worse than planned behind a treeline" is something a radio engineer can act on.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), one static page with no build step. Nothing is stored.
- Radar range equation for a Swerling 1 target with one coherent dwell: detection probability is `Pfa^(1/(1+SNR))` with `Pfa` of 1e-6. The slowest visible speed is three Doppler bins of ground clutter; the fastest unambiguous speed comes from the pulse rate.
- The loss fit is maximum likelihood on the hits and misses, in 0.1 dB steps. Intervals are Wilson 90%.
- Tests: pytest covers the range equation, the loss fit, the verdict rules and refused input.
- Not included: false alarm analysis, multipath, tracking across several looks, or fusion with other sensors. The model export is text only and has not been checked in a SysML tool.

```sh
pip install -e . && uvicorn radardesk.api:app --port 8080
```

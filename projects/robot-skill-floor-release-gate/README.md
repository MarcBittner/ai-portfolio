# Is this robot skill ready for the floor?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://robot-skill-floor-release-gate-demo.tanglement.dev)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

A humanoid arm learns to set a tote down in simulation. The page tests the learned controller
under five floor conditions, checks delay and power on the robot's computer, and decides ship or
hold. Collecting teleoperation data for a failing condition trains it again and adds to the bill.
A release note says what was decided and why.

**Live demo: [robot-skill-floor-release-gate-demo.tanglement.dev](https://robot-skill-floor-release-gate-demo.tanglement.dev)**

![The verdict](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/robot-skill-floor-release-gate/docs/screenshot.png)

The robot, trials, power figures, rates and costs are invented. The simulator is a small one-axis
model written for this page, not MuJoCo or Isaac Sim, and the "policy" is four controller numbers
found by search, not a neural network. The model sizes are a lookup table of delay, power and noise.
Nothing a visitor enters is stored.

## Stack

Python and FastAPI, React and TypeScript.

## Run it

```
cd web && npm ci && npm run build && cd ..
pip install -e .
WEB_DIST=web/dist uvicorn skillgate.api:app --port 8080
```

## Test it

```
pip install -e '.[dev]' && pytest
cd web && npm test && npm run typecheck
```

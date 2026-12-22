# learned-planner-fallback-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://learned-planner-fallback-gate-demo.tanglement.dev

![policy comparison and failure modes](docs/screenshot.png)

A robot can plan a path the slow, reliable way or ask a small neural network for a fast guess that is sometimes wrong. This demo trains a second model to judge each guess before the robot moves, and falls back to the slow planner when confidence is low. The logs are simulated.

## Try it
1. Press **Generate logs, train, calibrate** and wait a few seconds. A table shows how often the learned plan works and how well the confidence matches reality.
2. Under **2. Evaluate in the loop**, compare **learned planner only**, **classical planner only** and **gated**. A silent failure is a plan the gate trusted that then collides.
3. Move the **Use learned plan when confidence** slider to `0.50`. More learned plans are used and silent failures rise.
4. Set **Data** to **new cell layout (obstacles crowd the line)**. The learned plan fails far more often and the gate falls back almost every time.
5. Under **3. Look at single scenes**, press **scene 4** or another listed scene to see both paths and the decision.

## Why it is built this way
- The models only propose and predict. Collision checks and the classical search are plain geometry.
- Confidence is calibrated on logs the models never saw, so a threshold means what it says.
- The gate is judged by the collision checks it saves and the failures it lets through, not by accuracy alone.
- A fixed seed makes every run repeatable.

## Technical details
- Python 3.11, numpy, FastAPI, one static page.
- A small network imitates a classical planner that searches 441 via-points; a 25-check local search repairs its guess. A second network predicts success, with temperature scaling.
- Tests (pytest) cover geometry, the planners, the gate and the API.
- Not included: a real robot, three-dimensional motion, deep learning frameworks.

```sh
docker build -t learned-planner-fallback-gate . && docker run -p 8080:8080 learned-planner-fallback-gate
```

# Fit an orbit through a differentiable simulator

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://orbit-gradient-fit.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![JAX](https://img.shields.io/badge/JAX-cross--checked-5C6BC0)](https://docs.jax.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A simulator run with its derivatives, then used backwards: from noisy position fixes it
recovers an object's drag, sunlight push and start error, with an uncertainty on each.
It also shows where such gradients stop being right.

**Live demo: [orbit-gradient-fit.demo.tanglement.ai](https://orbit-gradient-fit.demo.tanglement.ai)**

The object, the observations and every value are invented.

## Try it

Press **Start the tour**, or:

1. **Fit the orbit.** Then set **Orbits observed** to 1 and fit again: the sunlight value loses almost all certainty.
2. **Check gradients.** Automatic derivatives beside central differences.
3. **Compare the shadows.** An `if` statement gives a slope of zero. Pick a 5 km edge and 90 points to break the soft one.
4. **Measure all settings.** Error and cost of three integrators at five step sizes.

## How it works

| Part | Where |
|---|---|
| Forward-mode automatic differentiation (dual numbers) | `src/orbitfit/dual.py` |
| Orbit, drag, sunlight pressure and shadow; Euler, midpoint and RK4 | `src/orbitfit/model.py` |
| Levenberg-Marquardt fit and 1-sigma uncertainty from the Jacobian | `src/orbitfit/fit.py` |
| Gradient, shadow and step-size checks | `src/orbitfit/checks.py` |
| The same equations in JAX (`lax.scan`, `jacfwd`) | `src/orbitfit/jax_model.py` |

The web service runs plain Python. A test runs the JAX version and holds its position and
Jacobian to the Python ones.

## Limits

- Two dimensions, a point mass Earth, an exponential atmosphere, a fixed Sun direction. No attitude.
- The uncertainty comes from the linearised fit and assumes the noise level is known.
- Forward mode suits four parameters. Many parameters, such as network weights, need reverse mode.
- Nothing here runs on a GPU.

## Run it

```bash
pip install -e ".[dev]"
pytest
uvicorn orbitfit.api:app --port 8080
```

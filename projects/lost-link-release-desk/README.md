# Lost-link release desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lost-link-release-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A release goes to remote stations over links that drop. A station that waits for the control
desk to confirm, and puts the old version back when no word comes, recovers from a release that
cuts it off. This simulation shows that, what it costs, and a check of who can reach what.

The stations, people and times are made up. Nothing is installed anywhere.

## Try it

1. Press **Take the guided tour**, or set the rollout yourself and press **Roll out**.
2. Clear the self-revert box and roll out the same release: stations now need a visit.
3. Choose the sound update: a storm longer than the wait undoes a good install.
4. Press **Check the policy**, delete the last entry and check again.

## What it does

| Part | What it does |
|---|---|
| Rollout | Waves, a confirm window, self-revert, a hold during field operations, a halt rule |
| Station log | Each station's events by minute |
| What to do next | Visits, new credentials, retries |
| Network policy | Eight access rules checked against a deny-by-default list |

## Limits

- It is a model in minutes, not a deployment tool: no real agent, package or signature.
- The policy form follows the shape of a tailnet policy but is not Tailscale's full syntax.
- Four hours are modeled. A station unheard from by then is reported on what it runs.

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/lost-link-release-desk
./run.sh setup && ./run.sh test && ./run.sh serve
```

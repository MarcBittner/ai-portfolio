# Where should AI go first in an ad team?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-rollout-blueprint.demo.tanglement.ai)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

A client wants to roll out generative AI and asks to start with the most visible work. This app takes six
workflows in a marketing team and sorts them into three waves by written rules: how often the work repeats,
its brand and legal risk, whether its inputs are ready and who is against it. It flags pilots that have run
for weeks with no owner or success number, and writes a blueprint only when those are decided and a named
person signs off.

**Live demo: [ai-rollout-blueprint.demo.tanglement.ai](https://ai-rollout-blueprint.demo.tanglement.ai)**

The client, Harbor Lane Drinks, and every figure are invented. No model is called.

## Try it

1. Press **Start the tour** and follow the five steps.
2. Set a stance to blocker, or untick **inputs ready**, and watch the workflow leave wave 1.
3. Press **Write the blueprint** with a pilot still undecided: it is refused and names the pilot.

## Run it

```bash
pip install -e ".[dev]"
pytest
uvicorn blueprint.api:app --port 8080
```

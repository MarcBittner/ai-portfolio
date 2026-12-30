# Phase Headroom Planner

A data center built in phases inside a converted building: can the planned power and cooling carry each
phase after one failure, and can the equipment be there by the date?

**Live demo: [phase-headroom.demo.tanglement.ai](https://phase-headroom.demo.tanglement.ai)**

The site and every figure are made up.

## Try it

1. Press **Check the phases**. Phase 1 has the capacity but is 16 weeks late, because of the generators.
2. Phase 2 is short of coolant distribution units.
3. Choose phase 2 and press **Run the failure test**. One step is expected to fail.
4. Raise the CDU count for phase 2 to 7 and check again.

## What it does

| Part | What it does |
| --- | --- |
| Capacity | Utility service, transformers, generators, UPS, CDUs, heat rejection and room air, each with N+1 or 2N, and the one that limits each phase |
| Schedule | Lead time plus install and commissioning weeks against each phase's target week, with order-by weeks |
| Failure test | A commissioning test sheet for one phase: what to fail, what should happen |
| Rack feed | Amps per rack and circuits per side with either side lost |
| Owner note | The findings in plain words |

It is a screening model, not a design. It does not check fault current, voltage drop, pipe flow, controls or
site conditions. The fixed assumptions are printed at the foot of the page.

## Run it

`PORT=8080 python3 -m server`, standard library only. Tests: `bash ci.sh`.

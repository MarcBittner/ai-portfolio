# parametric-package-deployment-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A customer deploys a parametric engineering engine on a real project. Someone has to take it from kickoff to a delivered engineering package: set the engine to the customer's standards, connect it to their CAD/BIM export and project-management system, run it, and hand over a package that the engineer of record can review. This desk is that job for three synthetic customer projects (an 800 VDC data-hall block, a 480 V substation, a 380 VDC campus pad). The engine sizes power feeders: current, breaker, conductor, parallel sets and voltage drop.

**Live:** https://parametric-package-deployment-desk.demo.tanglement.ai

Everything is synthetic and illustrative (copper ampacity and resistance values are simplified). It is not a calculation for construction and no engineer's stamp is implied.

## Try it (about three minutes)

1. **Deployment** shows the six stages from kickoff to delivered, and the same loads sized under each customer's template.
2. **Customer standards** is the template as YAML: system voltage, drop limit, derating, tag convention, sheet numbering and extension rules. Edit a value and save; the engine re-runs and your confirmation is withdrawn. Invalid values are refused with the reason. Press **Confirm standards**.
3. **CAD/BIM sync** reads the export. Tags such as `pb1_rk_a02` or `PB1-RK-A03 ` are renamed to the convention in one step. `Rack Feeder 7` cannot be guessed, so type the tag yourself. A missing length (campus pad) must be filled in.
4. **Package and delivery** lists the sized feeders. Delivery is refused until each gate is clear. A 450 kW feeder trips the customer's blocking rule, and **Split in two** clears it. **Deliver package rev A** then produces the drawing register, a checksum of the feeder schedule and the project-management payload (simulated, nothing is sent).
5. **Field notes** is where what the customer needed becomes a written requirement in the backlog.

## Why it is built this way

- **A new customer is a new template, not new code.** Standards and extension rules are data the engine reads; bad values are rejected at the seam.
- **Numbers can be re-derived.** Sizing is deterministic: current, standard breaker, smallest conductor that meets protection and drop, then parallel sets.
- **The gate is on the server.** The delivery refusal does not depend on the button being greyed out.

## Run it

```bash
pip install -e ".[dev]"
uvicorn pkgdesk.api:app --port 8080
pytest -q
```

## Technical details

Python 3.11, FastAPI, pydantic, PyYAML; single-page UI with no build step. `standards.py` validates the template, `engine.py` sizes feeders, `bim.py` holds the synthetic exports and tag reconcile, `state.py` holds project state, checks and delivery.

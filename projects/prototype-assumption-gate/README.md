# prototype-assumption-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://prototype-assumption-gate-demo.tanglement.dev

![squad board and the orbit integrator checks](docs/screenshot.png)

A scientist writes a prototype. Engineers rewrite it so it can run as a real service. The rewrite can pass every ordinary test and still lose what made the science right. This demo makes the scientist's assumptions into checks that block the release. The squads, scientists and problems are invented.

## Try it

1. Read the **Squad board**: under **Rewrites: usual test** all six rewrites say pass, but under **Rewrites: assumptions** three are broken.
2. In **Long-run orbit integrator**, **Rewrite 1: higher-order solver** is already selected. Press **Promote to production**: it answers **Blocked** and names the energy check.
3. Select **Rewrite 2: reuse the force** and press **Promote to production**: it answers **Shipped** and a line appears under **Release records**.
4. Press **Heat diffusion solver** on the board. **Rewrite 1: bigger step** keeps the total heat right and still produces temperatures below zero.
5. Press **Reset records** to start again.

## Why it is built this way

- The scientist's assumption is code next to the engineer's test, with its reason written beside it. The idea survives when the prototype is replaced.
- The server decides what can ship. The button is only a way to ask, so a script gets the same refusal.
- Each release record holds fingerprints of the code, the check limits and the results, so two runs can be compared exactly.
- No language model is involved. A release decision here has to be repeatable and easy to read.

## Technical details

- Python 3.11, FastAPI, one static page. No numeric libraries.
- `physics.py` holds the prototypes and rewrites: velocity Verlet and Runge-Kutta 4 for an orbit, explicit and implicit finite differences for heat, seeded Monte Carlo for radioactive decay. `gate.py` holds the checks and fingerprints. Results are computed when the server is first asked, then cached.
- Endpoints: `GET /health`, `GET /api/board`, `POST /api/promote`, `GET /api/records`, `POST /api/reset`.
- Tests cover which rewrite breaks which assumption, that each prototype meets its own, that results repeat, and that a blocked release leaves no record.
- Not included: sign-in, storage (records are in memory, shared by visitors), running code that visitors upload.

```sh
docker build -t prototype-assumption-gate . && docker run -p 8080:8080 prototype-assumption-gate
```

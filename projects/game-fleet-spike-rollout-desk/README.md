# Game fleet: traffic spike, live rollout, incident desk

A multiplayer game cannot be scaled like a normal web app. Every live game sits on one server, so a server can only leave when its games end, and one viral video can multiply traffic by ten in minutes. This demo shows how to reason about that with a simulator, a model that proposes the settings, and code that grades the model.

## What it shows

- **Spike and rollout simulator.** A fleet of game servers (50 games each, 3 minutes to start) takes a spike while a rolling update replaces every server. It reports games killed, players turned away, how many waited, servers used and cost in server-minutes.
- **A model proposes the policy, the simulator grades it.** The model writes autoscaling and rollout settings as JSON. Code rejects anything out of range, runs the simulation and says pass or fail. A model that suggests killing servers in a hurry fails visibly.
- **A runbook an agent can read.** Each run produces a structured runbook (settings, expected numbers, abort conditions, rollback) generated from the simulated result, not written freehand.
- **Incident triage with checked citations.** Three seeded incidents (database connections exhausted after a rollout, a bot flood on lobby creation, a message-broker slow consumer) come with logs, metrics, database and edge evidence. The model must cite evidence ids; code rejects invented ids and says whether the cited rows actually prove the labelled cause.

## Try it (about 3 minutes)

1. Open the page, pick **Viral video**, press **Run naive rollout**. Read the red line: games killed, players turned away.
2. Press **Ask for a better policy (model)**. Three columns appear: naive, default, and the model's policy graded by the simulator. The label says which model tier answered.
3. Open the **Incident triage** tab, pick an incident, press **Triage with the model**. Cited rows light up green; the check says whether they prove the cause.

If the shared model is busy or on its offline tier, the page says so and shows the code tuner or the code answer instead.

## Why it is built this way

The model never decides whether a rollout is safe. Safety is a number from a deterministic simulation, so the same input gives the same verdict every time and a wrong model answer cannot pass. The code tuner (a grid search of 144 policies) is the yardstick: it shows what the cheapest passing policy costs, so the model's proposal can be compared with something.

## Technical details

- Python 3.11, FastAPI, one static HTML page, no database. State is rebuilt on start.
- `sim.py`: one-minute ticks, 55 warm-up minutes then 180 measured. Arrival curves (steady, viral, evening ramp); game lengths 10/25/50 minutes (30/50/20%). Pods are `starting`, `ready` or `cordoned`; a cordoned pod takes no new games and leaves when empty or when `drain_deadline_min` passes (remaining games are counted as killed). Scale-in `terminate` kills games on the spot; `drain` cordons. Rollout cordons old pods only while ready capacity stays above demand, with surge pods added first.
- Policy settings and bounds: `min_pods`, `max_pods`, `target_util`, `headroom_pct`, `scale_up_step_pct`, `scale_in_cooldown`, `rollout_batch_pct`, `drain_deadline_min`, `scale_in`.
- `llm.py` calls the shared gateway (`LLM_GATEWAY_URL`) with short prompts; the answer's tier and label are shown in the UI. `tune.py` is the code-only search. `incidents.py` holds the seeded evidence and the citation check. `runbook.py` renders the YAML-style runbook.
- Endpoints: `GET /health`, `GET /api/config`, `POST /api/simulate`, `POST /api/propose`, `GET /api/incident/{id}`, `POST /api/triage`.
- Run locally: `./run.sh setup && ./run.sh serve`; tests: `./run.sh test`. Container: `Dockerfile`, listens on `$PORT`, 256 MB.
- Limits: a simulation, not a cluster. Pods are aggregated counts, game lengths are fixed classes, there is no network or database model.

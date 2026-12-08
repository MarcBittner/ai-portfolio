# Player forecast and pre-scale planner

A new game server takes about ten minutes to arrive. A streamer featuring your game takes one. This demo reads the plain-English notice about tonight, forecasts concurrent players, scales the Kubernetes fleet before the rush, and reports what every 1,000 player-hours costs on AWS and on Google Cloud.

Live demo: https://game-ccu-forecast-planner.demo.tanglement.ai

![Planner page](docs/screenshot.png)

## Try it (about 3 minutes)

1. Pick **Streamer Friday** and press **Read notice and plan**. The model reads the notice, code checks it, and the chart shows predictive capacity arriving before the players. Reactive scaling turns players away for 25 minutes; the forecast plan turns away none, at a small extra cost, and far below a fleet fixed at peak.
2. Press **Approve and apply (simulated)**. The audit row records it.
3. Pick **Hostile notice** (rejected, never sent to the model) and **Wrong day** (held for a person).
4. Set spot to **70%** and try to approve. The gate refuses and says why.
5. Run the **eval**.

The page always says which model tier answered, or that pattern rules did.

## Why it is built this way

- The model only reads text. A start time, multiplier or duration that is not written in the notice is thrown away. If the notice gives no number, the median of past events of that kind is used and labelled.
- Forecast, cost and capacity are plain code, so the same input gives the same plan.
- Nothing is applied without a pre-deploy gate and a person: capacity covers the forecast, the node limit holds, the day fits the budget, spot stays at or under half.
- The output is something a team can commit: a KEDA ScaledObject and Terraform node pools.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Player data is synthetic and seeded; node prices are illustrative list prices (`sim.CLOUDS`).
- `forecast.py`: median of the same weekday and time over three weeks, scaled by weekly growth, with event ramps on top. Backtest error is 3% or less on every weekday.
- `sim.py`: five-minute ticks, 100 players per game server, 8 servers per node, 10 minutes to add a node, 30 minutes of surplus before one is released. Strategies: fixed at forecast peak, reactive, predictive.
- `events.py`: model call through the shared gateway (`LLM_GATEWAY_URL`), JSON checked against the notice text; pattern rules when the model is down or answers badly.
- `plan.py`: KEDA cron and Prometheus triggers, EKS or GKE node pools, the gate. `/api/decide` recomputes the plan on the server, so a client cannot approve numbers of its own.
- Endpoints: `GET /health`, `GET /api/config`, `POST /api/read`, `POST /api/plan`, `POST /api/decide`, `GET /api/eval`.
- Run: `./run.sh setup && ./run.sh serve` (port 8147). `./run.sh test`, `./run.sh eval` (non-zero below the floor). The eval notices were written with the rules, so it guards regressions and does not measure the model.
- Limits: a simulation, not a cluster. Nothing is applied to a real account; the generated manifests have not been run against one. The audit log is in memory.

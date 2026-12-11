# virtual-phone-fleet-capacity-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A capacity and cost lab for a secure cloud that runs virtual phones and streams only encrypted pixels to each user's device. Three pools: virtual phones on bare-metal hosts in an East region, virtual phones on cloud VMs in a West region, and GPU hosts that run approved AI workspaces. You load-test a fleet plan against four situations (a normal day, a large regulated customer bringing its staff online at once, six months of growth, losing two East hosts), see which pool breaks first, what each plan costs per hour against the slots it actually uses, and get a dated list of what capacity to reserve and when. A language model proposes a better plan and writes a three-line memo; code grades the plan in the simulator and rejects any memo line that cites a finding or a number that does not exist.

**Live:** https://virtual-phone-fleet-capacity-lab.demo.tanglement.ai. The fleet, the prices and the traffic are invented; the arithmetic is real. It is a variant of device-fleet-capacity-lab with the same engine.

## Try it in three minutes

1. Open the page. A steady day is already run on the default plan: three pools, all meeting the target (95% of sessions wait under 30 seconds, under 1% rejected).
2. Press **Agency onboarding**, then **Run load test**. Sign-ins step to 3.5x at minute 20. All three pools turn red: waits above two minutes, a third or more of sessions rejected or timed out. The queue charts show when it happened.
3. Change **east hosts** to 16, **west hosts** to 20, **ai hosts** to 40 and run again: it passes, and the fleet cost shows what the onboarding costs per hour.
4. Open **Capacity model**. Move the growth slider. The table says in how many months each pool breaks and when its hosts must be ordered, given that bare-metal and GPU capacity takes 8 weeks to reserve and cloud VMs take 1. At 25% a month two pools are already late. Below it, the closed-form formula and the simulator are compared: they agree within one host.
5. Open **Planner (model)**, pick a scenario and press **Propose a plan** with *Offline* (a code search over 15 candidates), then switch to *Shared model* and press it again. The model's plan is graded by the same simulator, side by side with the code's. Press **Write the memo**: every line carries the finding it cites, and the page says whether the check passed.

If the shared model is busy or on its offline tier the page says so and shows the code answer instead.

## Why this fits a cloud scalability role

The role owns capacity planning, autoscaling and cost for a platform whose demand grows fast and arrives in steps when a large customer turns on. This lab is that job in small: it answers "when does each pool run out, and what must be reserved before then", shows the warm pool (autoscaling headroom) as a lever with its cost, prices every plan per hour so a production team can see cost against utilization, and treats a host failure as a scenario to plan for, not a surprise. The model only proposes and narrates; every number it states is checked against the simulator, which is how I use LLM tools in infrastructure work.

## Why it is built this way

An infrastructure owner has to answer "how much more traffic can this take, and when do we run out", not "what is the CPU now". So the numbers come from two independent methods that must agree (a queueing formula and a simulation), and the model only proposes and narrates. A model that suggests too few hosts fails visibly in the simulator; a model that invents a date or a host count is rejected by the memo check. The cheapest passing plan from the code search is the yardstick for any model proposal.

## Technical details

- Python 3.11, FastAPI, one static HTML page, no database. State is rebuilt on start. Container: `Dockerfile`, listens on `$PORT`, `GET /health`, 256 MB.
- `sim.py`: discrete-event simulation, 90 minutes per scenario, one pool per host type, independent pools. Slot lifecycle: *warm* (booted, idle) -> *busy* -> *recycling* -> *cold* (needs a boot). A request takes a warm slot at once, else a cold slot after the boot time, else waits in a bounded queue (`queue_cap`; a full queue rejects, a wait over 120 s times out). A warm pool of `warm_pct` percent is topped up in the background. Host loss removes slots (busy ones leave when their session ends) and a replacement host arrives after a delay. Session lengths are log-normal, arrivals Poisson with a step multiplier; the random seed is fixed so the same plan gives the same result.
- Target (SLO): p95 wait of 30 s or less including boot, at most 1% rejected or timed out.
- `capacity.py`: Erlang C for slots needed at a given load; growth curve versus current slots gives months to breach; order-by month is breach month minus host lead time. `tune` searches warm percentage and host counts per pool for the cheapest passing plan. `findings` builds the cited facts; `verify_memo` checks every line has a known finding id and that every number in the line appears in the cited findings.
- `llm.py` calls the shared gateway (`LLM_GATEWAY_URL`) with short prompts; tier and label are shown in the UI. The plan answer must be one JSON object inside the bounds in `sim.BOUNDS`.
- Endpoints: `GET /health`, `GET /api/config`, `POST /api/simulate`, `GET /api/capacity`, `POST /api/propose`, `POST /api/memo`.
- Eval and gate: `./run.sh eval` prints default versus tuned plan per scenario, model versus simulator host counts and the memo-check controls, and exits non-zero on regression. Tests: `./run.sh setup && ./run.sh test`.
- Limits: a model of a fleet, not a fleet. Pools do not share hosts, there is no network, storage or control-plane model, failures are host loss only, and all prices and lead times are invented.

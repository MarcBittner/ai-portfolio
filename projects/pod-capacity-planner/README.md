# pod-capacity-planner

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://pod-capacity-planner-demo.tanglement.dev

![pod capacity planner screen](docs/screenshot.png)

A data-center operator wants to plug in more servers and needs to know whether the power and cooling can take it. This demo builds a model of one pod of twelve racks from patchy sensor readings, answers "can we add more load here, what needs to change, and what could go wrong?", and carries out the change one checked step at a time. The pod and all its data are invented.

## Try it

1. The page opens with **Add load (kW)** 24, **Where** *Either row* and **Must survive one CRAH failure** ticked. The **Answer** card says *Yes*, lists five steps and names the risks. A CRAH is one of the pod's three cooling units.
2. Press **Run plan**. The agent checks limits, acts and reads the sensors at each step, and ends with *Completed*.
3. Set **What happens during the change** to *CRAH 2 fan degrades* and press **Run plan**. A rack reads hotter than predicted and the agent rolls back.
4. Set **Where** to *Row B only*, **Add load (kW)** to 30 and press **Ask**. The answer is *No*, because the row's power feed fills first.
5. Press **Train and compare** and wait a few seconds. The table shows the learned policy costing less than today's fixed settings, with no time over the temperature limit.

## Why it is built this way

- The thermal model keeps the shape of the physics (supply air, rack power, recirculation) and fits three numbers per rack. A week of patchy readings can pin those down, and a large network could not be trusted on so little.
- Every estimate has an error bar, and limits are checked against its upper edge. Racks without sensors get wider bars, so missing data makes the agent more careful.
- The limits are checked outside the planner, before each action, and the agent compares what it reads with what it predicted. A wrong model is caught during the change.
- The learned policy trains only on the model, with unsafe moves removed, and is scored on the simulated facility. It is shown next to two simple rules so you can see whether learning earns its place.

## Technical details

- Python 3.11, NumPy, FastAPI (`/docs`), one HTML page without a front-end framework.
- Model: Bayesian linear regression per sensored rack with an engineering prior. Unsensored racks borrow from sensored racks in the same position in the row.
- Agent: a search over supply temperature, fan speed and placement, then execution with limit checks (rack inlet, rack power, row busway, UPS, cooling capacity, loss of one CRAH) and rollback. It uses no language model.
- Reinforcement learning: tabular Q-learning over 96 steps of 15 minutes. Weights set the trade between energy cost, thermal margin and equipment wear. Training treats temperatures as settled; scoring includes thermal lag.
- Tests (pytest, run in CI): model accuracy and error bars, every step of every feasible plan inside limits, fault rollback, the policy against both baselines, and the API.
- Not included: a connection to real facility systems, computational fluid dynamics, and questions typed in free text.

```sh
docker build -t pod-capacity-planner . && docker run -p 8080:8080 pod-capacity-planner
```

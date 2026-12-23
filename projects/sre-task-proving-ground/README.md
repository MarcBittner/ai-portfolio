# sre-task-proving-ground

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://sre-task-proving-ground-demo.tanglement.dev

![checks for a memory incident task being fooled by three shortcuts](docs/screenshot.png)

AI models are trained and tested on reliability tasks: a broken system, and a program that decides whether the model fixed it. If that program can be fooled, for example by deleting the alert that was firing, the model learns to cheat. This demo lets a task author prove the checks on three broken systems, try a fix of their own, and review other authors' tasks. All systems, files and traffic are invented.

## Try it

1. With **Parcel lookup pods restart in a loop at the evening peak** selected under **Task**, press **Prove first-draft checks**. It says **Do not submit**: deleting the alerts, scaling to zero and removing the memory limit all pass.
2. Press **Prove hardened checks**. It says **Ready to submit**: both real fixes pass and the untouched system and all three shortcuts fail, each with its reason.
3. Press **2. Try a solution**, then **Broken system, untouched**. In `deployment.yaml` change `memory: 512Mi` to `memory: 768Mi` and press **Run hardened checks**. It says **Solution accepted**.
4. Press **3. Review queue**, then **Accept** under each of the four tasks. The first three are refused with the checklist item they fail.
5. Under **Author 08**, tick both boxes and press **Accept** again. It says **Accepted**.

## Why it is built this way

- Every task carries its cheats. A check is only trusted once the untouched system and each known shortcut fail it, so the shortcuts are written down next to the reference solution.
- At least two different correct fixes must pass. A check that demands one particular edit punishes a model for being right, and the review queue has a task that does exactly that.
- Checks judge behaviour over time (kills, failed requests, when a page fires), not which lines were edited. Where an edit would hide a fault, such as removing an alert, there is a check for that too.
- The systems are small deterministic models, not a live cluster. The same files always give the same result, which the review checklist tests by running twice.

## Technical details

Python 3.11, FastAPI, PyYAML and one static page. No model is called.

- `src/sretask/sim.py`: the three system models. It reads Kubernetes Deployment YAML and a Prometheus style rule file, limited to expressions of the form `metric > number` with `for:`.
- `src/sretask/tasks.py`: prompts, broken files, candidate solutions, first-draft and hardened checks.
- `src/sretask/review.py`: proving, the review checklist and the accept or send back rule. Verdicts are not stored.
- Tests cover every candidate against the hardened checks, the draft checks being fooled, the four review outcomes and rejected files.
- Not included: a real cluster, Prometheus, Grafana, Helm, Terraform or CI/CD. A production task would ask the same questions of a real sandbox.

Run it:

```bash
docker build -t sre-task-proving-ground . && docker run --rm -p 8080:8080 sre-task-proving-ground
```

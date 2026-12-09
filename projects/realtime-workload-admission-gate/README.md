# realtime-workload-admission-gate

Checks a multi-cluster Kubernetes service against the paved-path rules before it ships, and explains the verdict with verified citations.

**Live demo:** https://realtime-workload-admission-gate.demo.tanglement.ai

## What it shows

A platform team gives every real-time AI service the same paved path: replicas across zones, a disruption budget, limits, signed images, secrets from a store, latency-based autoscaling, canary rollouts and a p99 SLO. Paste or pick a service description and the gate answers block, review, pass or needs-info, showing which rule failed and why. Services described here are fictional.

The verdict (block, review, pass, or needs-info) comes from tested rules, never from the model. The model, when you switch it on, only explains the failing rules, and its answer is rejected if it cites a rule that did not fail.

## Try it (about 3 minutes)

1. Open the live page. A case is already loaded and checked.
2. Click the guided buttons in order: Healthy service; Single-zone failure; Two review items; Missing SLO: abstain.
3. Edit one fact in the JSON box and press "Run the check" to watch a verdict change.
4. Tick "also ask the shared free model" on a blocked case. The page labels which model tier answered and whether the answer was verified or rejected.
5. Press "Run the labelled-case eval" for per-class numbers.

## Why it is built this way

- Code decides, model narrates: the rules are plain data in `spec.json`; the same input always gives the same verdict.
- Missing facts produce "needs-info", not a guess.
- Every case in the sample set has a label, and `./run.sh eval` fails if accuracy drops below `baseline.json`.
- All data is synthetic.

## Technical details

- Python 3.11, FastAPI, one container, no database, about 256 MB.
- `core.py`: rule operators (lt, le, gt, ge, eq, ne, in, notin, has, lacks), verdict ordering (needs-info, block, review, pass), citation verifier.
- `gateway.py`: OpenAI-compatible client for the shared free LLM gateway (`LLM_GATEWAY_URL`); the tier and label it returns are shown in the UI.
- Endpoints: `GET /health`, `/api/config`, `/api/cases`, `/api/rules`, `/api/eval`, `POST /api/check`.
- Run: `./run.sh setup && ./run.sh serve`; tests: `./run.sh test`; eval: `./run.sh eval`.
- Rules in this build: 10; labelled cases: 14 (block, needs-info, pass, review).

# kube-paved-road-cli

A self-service path onto a shared Kubernetes platform. A product team describes the service it wants in ordinary words. The tool checks the request against the platform's standards, writes the Kubernetes files and SLO alerts, prices it, and drafts a short memo for product, finance and security. A person approves before any change is opened.

**Live:** https://kube-paved-road-cli.demo.tanglement.ai. All data and prices are synthetic, and nothing touches a cluster.

## Try it in three minutes

1. The **Cart pricing API** ticket is already loaded. It is blocked: one replica cannot meet 99.9% or carry the traffic, the image is `:latest`, and an API key sits in an environment variable.
2. Press **Apply every platform default**. The findings clear and the cost goes up. The table beside it shows what each availability target would cost.
3. Under the memo, press **Check the numbers**, then change one dollar figure and check again. The made-up figure is caught. **Ask the model to draft it** runs the same check on the model's text.
4. Open the generated files, type an approver name, and try **Open change** before **Approve**.
5. Load **GPU reranker**. Platform defaults fix the unsafe settings, but they cannot grant GPUs the team does not have. That stays a human decision.
6. The table at the bottom scores each guardrail against labelled requests.

From a terminal:

```
./run.sh setup
.venv/bin/kpr scaffold --sample messy            # blocked, exit code 2
.venv/bin/kpr scaffold --sample messy --fix -o out/
```

## Why it is built this way

- **Rules decide.** What is allowed, what it costs and whether it fits the team's quota are plain code with tests. A model never grants an exception.
- **The model has to show its source.** It may fill in a field the rules could not read, but only with words copied from the request, and only if the number is in those words.
- **A memo with an unsupported number is not shown as the answer.** The model's draft is checked against the computed figures; if it fails, the template memo is used and the rejected draft is shown with the reason.
- **The expensive choice is visible.** Asking for more nines changes replicas and the monthly bill on the same screen, which is the conversation a platform team has with its partners.

## Technical details

- Python 3.11, FastAPI, one static page, PyYAML. The CLI and the web API share `core.plan`.
- Output: Deployment (zone spread, locked-down security context), Service, ServiceAccount, HorizontalPodAutoscaler, PodDisruptionBudget, NetworkPolicy, ALB Ingress with WAF for public services, ExternalSecret, PrometheusRule with multi-window burn-rate alerts (14.4x, 6x, 1x), cost report, runbook.
- Layout: `spec.py` reads the request, `checks.py` guardrails and defaults, `cost.py`, `render.py`, `memo.py` (draft and number check), `platform.py` standards, prices and quotas.
- Model: set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint. Without it, rules and templates produce everything.
- Limits: the number check proves each figure exists in the computed facts, not that the sentence around it is true, so a person still reads the memo. The request reader is pattern based. The eval set was written to catch regressions, not to measure unseen phrasing. Approvals and the audit chain live in memory and reset on restart; the approver name is not authenticated. Prices are invented.
- `./run.sh test` for lint and tests, `./run.sh eval` for the gate, `./run.sh serve` on port 8041.

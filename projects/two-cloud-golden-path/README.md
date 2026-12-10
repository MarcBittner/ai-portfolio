# two-cloud-golden-path

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![change gate](docs/screenshot.png)

A golden path for a small platform team that runs on both Google Cloud and AWS and holds sensitive support-line conversations. An engineer describes a service in plain English. The tool checks it against platform standards, writes the infrastructure code for Cloud Run and Fargate, the Datadog monitors and the deploy pipeline, and then fails any later change that would make production less safe.

**Live:** https://two-cloud-golden-path.demo.tanglement.ai. All data is synthetic and nothing is ever provisioned.

## Try it in three minutes

1. Press **Call transcript scorer, both clouds (messy request)**. On the left is what the tool understood and the sentence each field came from. On the right are six findings, five of them blocking, each with a short note.
2. Press **Apply every platform default**. The findings clear.
3. Open **2. Generated pack**: one Terragrunt folder per cloud and environment, a Cloud Run module, a Fargate module, Datadog burn-rate and dead-letter monitors, and a pipeline that applies staging before prod.
4. Open **3. Approval and audit**. Approve, then Provision (simulated). Provision is refused before approval.
5. Open **4. Change gate**. Try **Debug fix: open the database** and **Silence a noisy pager**: both are blocked, with the offending line. **Safe change: more replicas** passes. Or paste your own diff.
6. The **Eval** tab scores every rule against labelled cases.

## Why it is built this way

- Code decides, the model narrates. Reading the request, the rules, the generated files and the gate are plain, tested functions. The model only explains a finding in two sentences, and its reply is shown only if every number in it appears in the facts.
- One request, two clouds. The same spec drives both modules, so a dead-letter queue or an audit retention rule cannot exist on one cloud and be forgotten on the other.
- Permissions come from what the service uses. A request for an admin role is reported and never copied.
- Guardrails run on changes, not only on creation. Most risk arrives in the small fix made later.
- The demo works with no model at all. The eval and the tests never call one.

## Limits

The generated code is a starting point: it is not applied against a real account, and module variables are not wired to a real network. The change gate matches known patterns line by line; it complements a plan-level policy engine and does not replace one.

## Technical details

- Python 3.11, FastAPI, one static page. No database.
- `src/twocloud/`: `intake.py` (request to spec), `rules.py` (nine platform rules with fixes), `generate.py` (Terragrunt, Cloud Run and Fargate modules, Datadog monitors, pipeline), `gate.py` (nine change rules, also a command line: `git diff | python -m twocloud.gate`), `llm.py` (grounded notes through the shared gateway), `evaluate.py` (per-rule precision and recall with a regression gate).

```bash
cd projects/two-cloud-golden-path
pip install -e ".[dev]"
pytest -q
python -m twocloud.evaluate
uvicorn twocloud.api:app --port 8080
```

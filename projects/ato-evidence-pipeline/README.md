# ato-evidence-pipeline

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ato-evidence-pipeline-demo.tanglement.dev

![a scan that blocks the pipeline, listing each failed check and its NIST control](docs/screenshot.png)

Before a government system may run, someone has to prove its security controls are in place, usually in long documents that go stale. This demo reads cloud security findings and builds those documents from them: the security plan, the list of open weaknesses with dates, and a check that stops a risky change. The account, findings and controls are invented.

## Try it
1. Keep **Claims portal account, as found** selected and press **Run the scan**. The black panel shows 13 failed checks, **gate: FAILED** and **exit code 1**.
2. Press **POA&M**. Each failure is now a weakness item with its controls, severity, owner, due date and milestones. **Download CSV** saves the list.
3. Press **SSP statements**, then **SC-28**, then **Reword with model**. A model draft is kept only if code verifies it. If the model is busy or the draft fails, the page says so and the plain statement stands. This can take a minute.
4. Press **Pipeline gate**, choose **Pull request: Terraform plan for a reporting service** and press **Run the scan**: three blocking findings. Then choose **Claims portal account, after the sprint** and scan again: the gate passes.
5. Press **Controls and readiness** for the status of each control, and **Test the checks** to see each check tried on a good input, a bad input and a missing field.

## Why it is built this way
- Documents are generated from the current findings, so they cannot be older than the last scan.
- Code decides whether a control is met, what blocks a change and when an item is due. The model only rewords, and code rejects a draft that drifts from the facts.
- A missing field counts as a failure, because silence is not evidence.
- The page reports readiness, never authorization. Only an authorizing official grants that.

## Technical details
- Python 3.11, FastAPI, one static page, no database. Runs are kept in memory and the list is bounded.
- `library.py` holds the declarative checks and the three snapshots, `engine.py` the evaluation, weakness list, gate and statements, `draft.py` the prompt and the draft verifier, `gateway.py` the model call.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the plain statements are used.
- Tests: pytest on the engine and the API, run in CI.
- Not included: a live cloud connection (the findings are sample exports), an official control crosswalk (the mapping is a short paraphrase), sign-in.

```sh
docker build -t ato-evidence-pipeline . && docker run -p 8080:8080 ato-evidence-pipeline
```

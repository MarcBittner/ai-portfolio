# self-serve-demo-environments

A customer engineering team that sells a Kubernetes platform needs a working demo on short notice, without anyone setting up a cluster by hand. This app gives them one place to get it: pick a scenario or paste the notes from a call, and get an isolated tenant cluster with a licence attached, a cost cap and a delete time. It also says which demos a new product release would break, and checks what colleagues contribute before it can touch live environments.

**Live:** https://self-serve-demo-environments.demo.tanglement.ai. All data is synthetic and no cluster is created.

![Call notes turned into a demo plan](docs/screenshot.png)

## Try it in three minutes

1. On **Launch a demo**, press **Prepare my demo**. The call notes become two scenarios, a draft opening in the customer's words and the steps to show. The request below is filled in for you.
2. It is **not allowed yet**: real GPU hardware needs a named approver. Type a name in **GPU approver** and press **Check this request**, then **Spin it up**.
3. Press **Move the clock 4 hours**. The environment deletes itself and the log shows nothing left behind.
4. **Scenario library** holds each capability as a field-ready scenario: value map, tell-show-tell script, sample workload and a recorded fallback.
5. **Release readiness** shows which scenarios the next release would break and the change each one needs.
6. **Contribution gate**: try the rushed Friday fix. It is blocked for privileged pods, no fallback, no expiry, cost and for editing the shared platform.

## Why it is built this way

- **Code decides, the model drafts.** Expiry, cost caps, approvals and isolation are plain tested rules. The model only proposes scenarios and words an opening.
- **The model cannot invent.** A scenario that is not in the library is dropped, an opening containing a number is rejected, and every draft is marked for a person to read before a customer sees it.
- **It says when it does not know.** Notes that match nothing get no plan.
- **Expiry is decided before creation.** Every environment has a delete time and a list of everything it created.

## Technical details

Python 3.11, FastAPI and one static page. State is in memory, one fleet per browser session.

| File | What it holds |
|---|---|
| `library.py` | the eight scenarios and the config keys each one sets |
| `env.py` | request rules, generated Namespace, ResourceQuota, NetworkPolicy and Argo CD ApplicationSet, fleet and expiry |
| `release.py` | renamed and removed settings in the next release, and the pull request checks |
| `assist.py` | the offline matcher and the model call with its output checks |
| `evals.py` | labelled call notes and a pass floor |

Run it:

```bash
pip install -e '.[dev]'
uvicorn demoenv.api:app --port 8080
pytest -q
python -m demoenv.evals
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible gateway to use a model; without it the built-in rules answer and the page says so.

The offline matcher is pattern matching and scores 15 of 18 on the labelled notes; the three it misses are phrasings that avoid the obvious words. The eval tab lists them. Cluster creation, prices and the release contents are simulated.

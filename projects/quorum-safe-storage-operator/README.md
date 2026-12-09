# quorum-safe-storage-operator

A replicated store keeps your data on three servers. When one of them, or a whole data center, fails, the quick fix is often the one that destroys data. This demo is an operator for such a store, spread over two Kubernetes clusters, where an AI proposes the recovery and code proves every step safe before a person can approve it.

**Live:** https://quorum-safe-storage-operator.demo.tanglement.ai (simulated clusters, invented data)

## Try it (about 3 minutes)

1. The page opens on "dc-a goes dark": two of three members stop answering and the third is 40 writes behind. Press **Load the tempting plan**. Forcing a new cluster from the survivor is refused, with the number of writes it would lose.
2. Press **Ask the AI for a plan**. The model's plan goes through the same gate. If it is refused, the model gets one retry with the reason; if that fails too, a plan found by exhaustive search is shown and labelled as such.
3. Type your name and press **Approve and apply**. The cluster view and the resource status update, and the approval goes into a hash-chained audit log.
4. Try **A volume dies** or **Upgrade 3.5 to 3.6**. Edit the plan by hand and try to get a harmful step past the gate.
5. Under **Review the code an assistant wrote**, open `force-when-stuck`. It reads sensibly and passes most drills, then loses acknowledged writes in one. Ask the model to review it and compare its answer with what the drills show.

## Why it is built this way

- **The model proposes, code decides.** A model can only emit a handful of typed actions. Each one is run on a copy of the cluster state, and a step that loses data, creates a second cluster, breaks quorum or upgrades out of order is refused.
- **Generated code is judged by what it does.** Recovery rules are run through failure drills. Reading them is not enough.
- **A person approves, and the check runs again at apply time.**
- **Design lesson on show:** two members in one cluster and one in another means losing the larger side stops writes. No operator logic fixes that; a third failure domain does.

## Technical details

| Piece | File |
|---|---|
| State, actions and safety rules (quorum, durable copy, split brain, upgrade order) | `src/qsop/world.py` |
| Failure drills and the tempting plans | `src/qsop/drills.py` |
| Gate and breadth-first search for the shortest safe plan | `src/qsop/gate.py` |
| Model prompt, parsing, one retry, code review | `src/qsop/planner.py` |
| Recovery rules and the drill runner | `src/qsop/review.py` |
| Custom resource view; definition | `src/qsop/resource.py`, `deploy/crd.yaml` |

Limits: the clusters and the store are a model in memory, not a running Kubernetes operator or a real consensus implementation. Replication is simplified (one write counter per member, no terms or log divergence), and fencing is assumed to work once applied.

Run it:

```
pip install -e '.[dev]'
pytest -q
python -m qsop.evaluate
uvicorn qsop.api:app --app-dir src --port 8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to enable the model. Without it everything else works and the page says the model is unavailable.

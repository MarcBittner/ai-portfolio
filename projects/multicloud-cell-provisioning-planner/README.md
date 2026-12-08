# multicloud-cell-provisioning-planner

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A change planner for a fleet of Kubernetes cells spread over AWS, GCP and Azure. You declare the state you want; it works out exactly what would change in each cell, checks whether the change is safe, proposes a safer plan, and refuses to apply anything until a named person approves that exact plan. A language model writes the plain-language notes; it never decides whether a change is safe.

**Live:** https://multicloud-cell-provisioning-planner.demo.tanglement.ai. The fleet is synthetic and the apply is simulated.

## Try it in three minutes

1. The page opens on **December release train**: seven cells (three clouds, three DR pairs, one staging cell) and a change set with a rollout in four waves. Press **Analyze**. You get the per-cell diff (live value to desired value), the vCPU used against each quota, and the share of traffic each wave touches against the 30% cap.
2. Open **Findings**. Five problems are raised, each with numbers computed from the document: a pool asking for 448 vCPU against a quota of 400, a setting that does not exist on that cloud, a Kubernetes upgrade that skips a minor version, a change that would undo a manual hot fix, and both halves of a DR pair changing in the same wave. Each comes with a fix that was re-checked, and a diff; **Explain with model** puts it in plain words.
3. Open **Approve and apply**. Press *Apply as requested*: it is blocked, with the list of findings. Then type an approver name, tick the box and apply the proposed plan: waves run in order and a hash-chained audit trail is written. Without a name the button stays off.
4. Press **Ingress bump, everywhere at once**: a harmless-looking component bump sent to all seven cells in one wave. The blast-radius check blocks it (100% of traffic against a 30% cap) and the proposed plan is a canary wave plus four waves of at most 30%, never both halves of a DR pair together.
5. Press **Small capacity nudge**: three small changes inside every limit. Expect no action.
6. **Bring your change** takes your own YAML; **Eval** scores the checks against stored answer keys.

## Why it is built this way

- Code decides, the model narrates. The diff, quota arithmetic, provider rules, version policy, DR-pair rule, blast radius and wave sequencing are plain tested functions. The model phrases facts that code computed, and its reply is shown only if every number in it appears in those facts. Otherwise a template is shown, and the label says so.
- The cloud differences are explicit. Autoscaler and storage class values are checked against what each provider offers, and the fix translates to that provider's own equivalent, so the team asking for a change does not need to know which cloud a cell is on.
- Safe change is the product. Blast radius is a number per wave, DR partners are never changed together, staging goes first, and upgrades move one minor version at a time.
- A fix is only offered if it holds: it is applied to a copy, the document is checked again, and the fix must clear its finding without creating a new one.
- Approval covers a specific plan. The approval carries the hash of the proposed plan; if anything changed since it was reviewed, apply is refused.
- The demo runs with no model at all. The eval and the tests never call one.

## Run it

```bash
cd projects/multicloud-cell-provisioning-planner
pip install -e ".[dev]"
uvicorn cellplan.api:app --port 8041      # open http://127.0.0.1:8041
pytest -q
python -m cellplan.evaluate               # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-written notes.

## Technical details

- **Document.** One YAML file: `policy` (`max_wave_traffic` percent per wave, `max_minor_step`), `cells` (cloud, region, tier, traffic share, `dr_pair`, `quota_vcpu`, `manual_overrides`, and the `live` state: Kubernetes version, autoscaler, storage class, node pools, component versions, replicas, backup), `changes` (per cell, dotted-path overrides applied to live to give the desired state) and `rollout` (`all-at-once` or an ordered list of waves). Bad input is a 422 naming the problem. The built-in fleet and scenarios are in `src/cellplan/scenarios/`.
- **Diff** (`model.py`). Live and desired are flattened to dotted paths and compared; each difference is an operation of kind upgrade, component, capacity, scale or config. vCPU use is pool count times the instance's vCPU from a small table.
- **Checks** (`checks.py`), one per finding code: `QUOTA_EXCEEDED`, `PROVIDER_MISMATCH` (autoscaler and storage class per cloud), `UPGRADE_SKEW` (more than the allowed minor step, or a downgrade), `UNMANAGED_DRIFT` (a change touches a path listed in `manual_overrides`), `DR_PAIR_COLLISION` (both partners change in one wave), `BLAST_RADIUS` (traffic share of a wave above the cap, equal to the cap passes).
- **Fixes and sequencing** (`fixes.py`). Quota: shrink the largest pool by the excess. Provider: the target cloud's equivalent value. Skew: one minor now, the rest as a later change. Drift: keep the live value. Sequencing: non-production cells first as the canary wave, then production cells largest first into the first wave that stays under the cap and does not hold their DR partner. Each fix is verified alone against the original document and all together.
- **Apply** (`engine.py`). Needs a non-empty approver and the hash of the proposed plan (sha256 of the change set and waves). `requested` with findings is refused with 409 whatever the approval; a stale hash is refused; otherwise it walks the waves, writes an approve entry, a wave-start, one entry per cell, a health gate and a completion entry, chained by sha256. Nothing is persisted and nothing real is touched.
- **Model path** (`llm.py`). One call per plan summary (90 tokens) and per finding (70 tokens) to `{LLM_GATEWAY_URL}/v1/chat/completions` with the visitor id forwarded; tier and label are shown. On a gateway error (including HTTP 429), an offline tier or an ungrounded reply the template is used. Identical guided requests are served from the gateway cache.
- **Eval** (`evaluate.py`, report in `eval-report.md`): three scenarios with stored answer keys of exact finding ids (cell included), nine expected findings across six codes, one no-action control. Precision, recall and F1 per code, fix verification, proposed plans that pass the checks, every proposed wave under the cap. The tests break a key and give the control a fault on purpose to prove the eval fails.
- **Limits.** The language is Python, not Go; a production planner of this kind would be Go controllers and workflows, and this demo shows the decision logic only. The provider tables cover autoscaler and storage class, not the full surface of EKS, GKE and AKS. Health gates and applies are simulated.

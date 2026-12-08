# inference-platform-onboarding-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![a mining-style signup held for review, with the tenant quota and the evidence behind each fraud signal](docs/screenshot.png)

The control-plane work a GPU inference platform needs before a customer can run anything: sign the customer up, decide whether to trust the signup, give them an isolated Kubernetes tenant with a hard GPU quota, and admit the GPU hosts they bring. Each step shows its evidence and produces something you can apply.

**Live:** https://inference-platform-onboarding-desk.demo.tanglement.ai. All customers and hosts are invented.

## Try it in three minutes

1. **Customer signup.** Press **1. Support-bot startup**. Score 0, approved on the standard tier with a GPU cap and spend cap, and the page shows the Namespace, ResourceQuota and default-deny NetworkPolicy that would be created for the tenant.
2. Press **3. Mining in other words**. The use case describes proof-of-work hashing without using a mining keyword. The rules score it 0. A model reads the sentence, names the category and quotes the words that justify it; the quote is checked against the text, and only then does it add a signal. Result: held for a person, trial tier (1 GPU, 25 dollars, prepay). Untick the model box and press Review again to see the rules alone approve it. The page always says which tier answered.
3. Press **4. Stolen card pattern**. Throwaway email, card and signup countries differ, prepaid card on five accounts, 16 GPUs on day one: rejected, no manifest, every signal listed with its evidence. Press **Summary** for the one-paragraph write-up; if the model states a number that is not in the computed facts, the template text is shown instead.
4. **GPU host.** Press **A. Healthy NVIDIA host**: every check passes and a Node label and taint manifest is issued. Press **B. AMD host, old stack**: three blocking fixes (driver, IOMMU, cgroup v2) and no manifest. **D** is a Gaudi host; the resource name and device plugin follow the vendor.
5. **Eval** shows 16 labelled signups scored by the rules alone, with the one dangerous miss (the paraphrased mining case) and the one false hold.

## Why it is built this way

- The score is a sum of named, weighted signals with evidence. A model never sets the decision; it can add one verified signal, and a model-only signal can hold a signup but never reject it.
- Mining and resale language always goes to a person, because rejecting on a phrase is how a platform loses honest customers.
- The tenant is created from the decision: the quota is the approved GPU count, and a rejected signup creates nothing.
- Host admission refuses to emit a join manifest until every blocking check passes, so an unqualified machine cannot take workloads. Clock sync warns only.
- Hardware-agnostic: vendor names, driver minimums, device plugins and extended resource names live in one table.
- The page works with no model at all. The tests and the eval never call one.

## Run it

```bash
cd projects/inference-platform-onboarding-desk
pip install -e ".[dev]"
ruff check src tests && pytest -q
PORT=8080 uvicorn ipd.api:app --app-dir src   # set LLM_GATEWAY_URL to enable the model path
```

## Technical details

- Python 3.11, FastAPI, one static page, PyYAML for the generated manifests. `GET /health` for the host; 256 MB container; state-free.
- `signals.py`: eight rule signals (disposable email, country mismatch, prepaid card, card reuse, GPU burst, no web presence, mining text, resale text), thresholds hold at 30 and reject at 60, quota tiers (new accounts cap at 8 GPUs).
- `llm.py`: shared OpenAI-compatible gateway client. Classification max 50 tokens, narration max 90; offline, 429, bad JSON and ungrounded numbers all fall back to rule or template text with the reason in the label.
- `manifests.py`: Namespace, ResourceQuota (GPU for NVIDIA and AMD, memory, pods), NetworkPolicy allowing ingress only from the gateway namespace and DNS egress only.
- `nodes.py`: `key: value` host report parser; nine checks (vendor, driver minimum, container runtime, GPU count, uncorrected ECC, IOMMU, cgroup v2, free disk 500 GB, link 25 Gbps, clock sync).
- `evaluate.py`: 16 labelled signups, per-class precision and recall, unsafe approvals and false holds listed by name.
- Endpoints: `POST /api/review`, `POST /api/node`, `POST /api/summary`, `GET /api/eval`, `GET /api/samples`.

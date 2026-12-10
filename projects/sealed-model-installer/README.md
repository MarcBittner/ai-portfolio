# sealed-model-installer

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A drug company will not send its compound structures to a software vendor, so the vendor's models have to run inside the company's own environment. This app is the installer for that: it checks a partner's environment, refuses to install anything that would let data out, installs, and hands the partner a signed security report that the partner can check without taking the vendor's word for it.

**Live:** https://sealed-model-installer.demo.tanglement.ai. The partners are synthetic and the install is simulated.

## Try it in three minutes

1. The page opens on the **installer's defaults** at a pharma partner: seven checks fail. The table lists every connection that would leave: images from a public registry, usage events to the vendor, assay results to an outside model.
2. Press **Seal this install**. Each fix is applied and every check runs again.
3. Type your name and press **Approve and install**. Nothing installs without a named approver on the partner side, for that exact plan.
4. Press **Verify report**. Then add a hidden connection, remove a piece of evidence, or re-sign an edited copy: each is rejected.
5. **Ask the report** whether data leaves. The answer cites the evidence rows. Ask whether the vendor is SOC 2 certified: it says the report does not cover that.
6. Try the other partners: their own frontier-model key, an altered bundle, a GPU that is too small.

## Why it is built this way

- **The install is the security review.** Each question a partner's security team would ask is a check that runs before anything is installed, with the fix next to it.
- **The report is checked, not trusted.** Verification checks the signature and then derives every claim again from the evidence. A claim with no evidence does not hold.
- **The partner chooses the model per task**, open-weight inside the environment or a frontier model with its own key, and only data the written agreement names may go out.
- **The model only words answers.** Code picks the claim and the evidence. The verdict line is written by code. A reply that gives its own yes or no, cites nothing, cites something it was not given, states a new number, uses mostly words that are not in the evidence, or drops a "no" the evidence has is thrown away.

## Run it

```bash
pip install -e '.[dev]'
uvicorn sealed.api:app --reload      # http://localhost:8000
pytest -q
python -m sealed.evaluate            # exits non-zero if the gate fails
```

Set `LLM_GATEWAY_URL` to use a model; without it, answers come from a template and the page says so.

## Technical details

| Part | File | What it does |
|---|---|---|
| Release | `src/sealed/release.py` | Engines with GPU memory needs, tasks with the data each would send, SHA-256 manifest |
| Environment | `src/sealed/environment.py` | Strict schema for the partner file; unknown fields are refused |
| Installer | `src/sealed/installer.py` | Nine checks, fixes, GPU placement, approval gate, evidence |
| Report | `src/sealed/report.py` | Claims derived from evidence, Ed25519 signature, verification |
| Questions | `src/sealed/ask.py` | Routes a question to a claim or declines; validates the model's citations and numbers |
| Eval | `src/sealed/evaluate.py` | Six environments with answer keys, labelled questions per class, three altered reports |

Limits: the install, the network and the egress probe are simulated; artifacts are small synthetic files (their digests are real). The signing key is generated when the process starts; a real one would live in a key service and its public half would reach the partner separately. The labelled questions are a regression gate for the keyword router, not a measure of how it does on unseen wording.

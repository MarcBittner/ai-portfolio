# AI compliance gap assessor

Takes a proposed product change, including an AI feature, and produces a preliminary compliance gap assessment: which controls it touches, what evidence exists, what is missing, who owns the fix and by when. The same finding is mapped to SOC 2, ISO 27001, ISO 42001, HIPAA, PCI DSS and AIUC-1 domains, so one remediation shows up as progress against several frameworks.

Live demo: https://ai-compliance-gap-assessor.demo.tanglement.ai

The company, controls and evidence are synthetic. The control library is a short paraphrase made for the demo, not the text of any standard.

## Try it (about 3 minutes)

1. Choose **AI summaries for shared folders** and press **Assess this change**. The summary shows how many controls apply, the status mix, and gaps by priority and framework.
2. Click the top finding. You see the requirement, the evidence on file (policy versus proof it is operating, age, exceptions), the framework references and the remediation owner and due date.
3. Press **Draft wording with model**. A language model rewrites the standard remediation as one plain ticket sentence. Code rejects the draft if it drops the control id or the deadline, repeats the input, or adds a figure that is not in the finding. The page says which model tier answered.
4. Give each gap a reviewer decision: accept, edit or reject. The memo stays locked until every gap has one, and every decision is in the audit log.
5. Open **Frameworks**, **Evidence register** and **Eval**. Try the other two samples, or write your own change.

## Why it is built this way

- **Code assesses, the model only phrases.** Which controls apply, whether evidence shows a control operating, and priority are plain tested code. A policy with no proof of operation is "design only", operating evidence older than a year is "out of date", and a failed test is an "exception". The model never sets a status.
- **The reviewer stays accountable.** Nothing reaches the memo without a named decision, and model text is marked as such.
- **The mapping is measured.** A labelled set of change descriptions checks whether the trigger rules find the controls a person would pick, with a dev/holdout split and a regression gate. The holdout number is lower than dev; that is the honest one.

What it does not do yet: read real evidence from cloud or ticketing systems, interpret a change description that uses none of the trigger words (the model is not used for scoping), or reflect the current text of any standard. The eval set is small (14 changes); it shows the method, not production accuracy.

## Run it

```
pip install -e ".[dev]"
uvicorn gap.api:app --port 8080
python -m gap.evaluation
pytest -q
```

Set `LLM_GATEWAY_URL` to enable model drafting.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, in-memory state (reset on restart), no database. 256 MB container, non-root, read-only root, `GET /health`, port from `$PORT`.
- **Data (`src/gap/data`):** 24 controls in six themes (access, data protection, monitoring, change, third parties, privacy, incident, availability, AI governance), each with criticality, owner, standard remediation, per-framework references and trigger terms; 25 evidence items with kind (design or operating), date and result.
- **Trigger (`engine.trigger`):** terms of four characters or more match word prefixes, shorter ones whole words, phrases match as substrings. Output carries the matched words so every control shows why it applied.
- **Assessment (`engine.assess_control`):** no evidence -> missing; policy only -> design only; any failed operating evidence -> exception; newest operating evidence older than 365 days from the fixed as-of date (2026-11-30) -> out of date; else covered.
- **Priority:** criticality (3/2/1) times status weight (covered 0, design only or out of date 2, missing or exception 3); at least 9 is P1 (30 days), at least 6 P2 (60), otherwise P3 (90).
- **Model draft (`draft.py`, `api._model_draft`):** one call through the shared gateway with `max_tokens=60` (one worked example in the prompt, because the small CPU model needs it). `verify_draft` requires the `[Cnn]` citation and the `N days` deadline, rejects echoed prompt labels and any number not in the task text. The gateway's offline tier is reported as no model and the standard text stands. A rejected draft is counted at `/api/metrics`.
- **Eval (`evaluation.py`):** 14 change descriptions (8 dev, 6 holdout; 2 unrelated changes that must trigger nothing). Trigger terms were adjusted using the dev split only. Gate: holdout recall at least 0.80, unrelated changes clean, holdout recall and precision within 0.02 of `data/eval_baseline.json`. Known limit: the baseline was recorded from the current rules, so the gate guards against regression, not against a wrong baseline.
- **API:** `POST /api/assess`, `POST /api/assess/{id}/draft/{control}` then `GET /api/job/{job}`, `POST /api/assess/{id}/decide`, `GET /api/assess/{id}/memo` (409 until every gap is decided), `GET /api/eval`, `/api/audit`, `/api/evidence`, `/api/controls`.

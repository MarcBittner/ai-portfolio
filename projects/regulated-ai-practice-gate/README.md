# Regulated AI practice gate

A governance and production-safety gate for an AI engineering practice that delivers LLM features, agents and data pipelines inside its clients' cloud environments, for clients in healthcare, life sciences, hospitality and the public sector. It reads one row per deployment and checks what the practice lead must be sure of before anything reaches production: was the client security review done, does the deployment meet the reference architecture for identity, access control and audit logging, is any agent acting autonomously without a person watching, was consultant-built work reviewed, is AI coding tooling on a managed account, and is agent work on the right delivery model. A language model explains each problem in plain words; it never decides whether something is a problem, and nothing changes until a person approves it. Every approval and change is written to a hash-chained audit trail.

**Live:** https://regulated-ai-practice-gate.demo.tanglement.ai. All clients, systems and data are synthetic.

Variant of `ai-practice-delivery-gate` with regulated-industry clients and a compliance-officer gate.

## Try it in three minutes

1. Press **Analyze the sample**. Six deployments load and eight problems appear, ranked by a computed priority. Press **Explain** on any card: the label says which model wrote the sentence.
2. Find **Autonomous agent without human oversight** on the hotel booking-concierge agent. Type a name, press **Approve**, then **Apply (simulated)**. The finding disappears and the Audit tab shows two hash-chained entries. Press Apply before Approve on another card: it is refused.
3. Open the same finding on the prior-authorization triage agent. It works on patient data (PHI), so approval is blocked here: the client compliance officer has to agree.
4. Pick the **edge cases** sample: an autonomous agent that has a person overseeing it is fine; an adverse-event intake automation that runs autonomously on regulated data with missing access controls is not.
5. Open the **Eval** tab: per-rule precision and recall against hand-written answer keys, and whether every proposed fix really clears its finding without creating a new one.
6. Or paste your own list as JSON on **Bring your data**.

## Why it is built this way

- Code decides, the model narrates. Rules, priorities and gates are plain tested functions. The model's reply is shown only if every number in it appears in the facts; otherwise a template is shown and the label says so.
- Agents get autonomy by exception: the default fix always moves an agent to act-with-approval, and a human decides.
- The practice standards (security review, reference architecture, managed tools, lead review) are rules with answer keys, so they are applied the same way on every engagement.
- A fix is only offered if it verifies: the patched list is re-run through the same rules and must clear its finding without creating a new one.
- The demo runs with no model at all. The eval and the tests never call one.

## Why this fits a director of engineering for an AI practice

- **AI governance in regulated industries.** The practice's production standards are written as rules with answer keys, so an evaluation framework, audit trail and safety controls are applied the same way on every client engagement.
- **Evaluation and promotion.** Nothing is promoted to production unless the gate is clear, and every proposed fix is re-run through the same rules before it is offered. The Eval tab reports per-rule precision and recall with floors that fail the build.
- **Agentic deployments.** Agents get autonomy by exception; on regulated data the client's compliance officer decides, not the delivery team.
- **Practice machinery.** The same checks double as the onboarding standard for new engineers and the review checklist for team leads across a span of engagements.

## Run it

```bash
cd projects/regulated-ai-practice-gate
pip install -e ".[dev]"
uvicorn practicegate.api:app --port 8030      # open http://127.0.0.1:8030
pytest -q
python -m practicegate.evaluate               # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model explanations.

## Technical details

- **Input.** A JSON list of deployments: `name`, `kind` (dashboard, automation or agent), `touches_regulated_data`, `identity_mgmt`, `access_controls`, `audit_logging`, `security_review`, `prod_approved`, `autonomy` (suggest, act-with-approval or autonomous), `human_oversight`, `built_by` (consultant or fde), `lead_reviewed`, `managed_ai_tool`.
- **Rules** (`engine.py`): `PE-SEC-001` approved without security review, `PE-IAM-001` identity, access or audit gap, `PE-AUTO-001` autonomous without oversight, `PE-REV-001` consultant-built release not lead-reviewed, `PE-TOOL-001` unmanaged AI coding tool, `PE-DEL-001` agent project on the consultant model. Priority is severity times 10, plus one per missing reference-architecture control.
- **Gate.** An autonomy change on a deployment that touches regulated data (PHI or citizen records) cannot be approved here; the client compliance officer decides.
- **Model path.** One call per finding to `{LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 60, visitor id forwarded. On a gateway error, an offline tier, or an ungrounded reply, the template is used.
- **Session state** is in memory (200 sessions, least recently used evicted). The audit log is a SHA-256 chain per session. Uploads are capped at 200 KB and 500 rows; the UI renders text with `textContent` only.
- **Eval** (`evaluate.py`, report in `eval-report.md`): three lists (main, clean, hold-out with exact limits); per-rule precision, recall and F1; fix re-verification. Floors: F1 0.95, fixes 100 percent. The tests also break a rule on purpose to prove the eval fails.
- **Limits.** Deployment properties are inputs, not discovered from client environments. Fixes are simulated changes to the list.
- **Stack.** Python 3.11, FastAPI, a single static page. One container, `$PORT`, `GET /health`, 192 MB.

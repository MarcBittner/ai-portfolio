# Clinical AI reference architecture review

Checks a proposed AI feature on a clinical trial data platform (RAG over study data, a copilot for data managers, a tool-using agent) against a reference architecture, and explains the verdict with verified citations.

**Live demo:** https://clinical-ai-reference-architecture-review.demo.tanglement.ai

## What it shows

When a clinical data platform adds LLM features, the hard part is not the model call. It is keeping subject data de-identified, keeping blinded teams away from unblinded data, putting a person between the agent and the record, and being able to show an inspector exactly what the model saw and who approved the result. This demo turns those standards into a review gate.

Pick a proposed feature or edit its facts. The gate answers block, review, pass or needs-info and names the standard that failed and why. A missing fact is never guessed. The verdict comes from tested rules, never from the model. The model, when you switch it on, only explains the failing rules, and its answer is rejected if it cites a rule that did not fail. Features and studies shown are fictional.

## Try it (about 3 minutes)

1. Open the live page. A reference design (a data-query copilot) is loaded and passes.
2. Click the guided buttons in order: RAG leaks unblinded data; Agent writes without review; Two review items; Unknown fact: abstain.
3. Edit one fact in the JSON box (for example set `audit_trail` to `false`) and press "Run the check".
4. Tick "also ask the shared free model" on a blocked case. The page labels which model tier answered and whether its answer was verified or rejected.
5. Press "Run the labelled-case eval" for per-class numbers.

## The reference architecture

| Rule | Standard | Severity |
|---|---|---|
| R1 | Model calls from .NET and Python services go through the platform AI gateway | block |
| R2 | Subject data is de-identified before the prompt | block |
| R3 | Retrieval is scoped to the caller's studies and blinding role | block |
| R4 | Human-in-the-loop before writes to clinical systems | block |
| R5 | Audit trail on every AI-assisted action (user, model, prompt version, sources, approver) | block |
| R6 | Answers cite their source records | review |
| R7 | Labelled eval gate in the release path | review |
| R8 | Observability covers quality, drift and cost | review |
| R9 | Guardrails on input (injection) and output (policy) | review |
| R10 | Fallback model or degraded mode | review |

## Why this fits a principal architect role on a clinical data platform

- It is a reference architecture written as code: data ingestion and retrieval, model integration, inference, monitoring and human-in-the-loop are each a named, testable standard.
- Responsible AI is enforced, not described: privacy, explainability (cited sources), auditability and guardrails decide the verdict.
- It shows how to operationalize AI rather than prototype it: the gate has a labelled eval with a regression baseline, and the model's output is checked before anyone sees it.
- Teams can use it in design review: the rules are plain data in `spec.json`, so an architecture board can change a standard without touching code.

## Why it is built this way

- Code decides, model narrates: the same input always gives the same verdict.
- Missing facts produce "needs-info", not a guess.
- Every case has a label, and `./run.sh eval` fails if accuracy drops below `baseline.json`.
- All data is synthetic.

## Technical details

- Python 3.11, FastAPI, one container, no database, about 256 MB.
- `core.py`: rule operators (lt, le, gt, ge, eq, ne, in, notin, has, lacks), verdict ordering (needs-info, block, review, pass), citation verifier.
- `gateway.py`: OpenAI-compatible client for the shared free LLM gateway (`LLM_GATEWAY_URL`); the tier and label it returns are shown in the UI.
- Endpoints: `GET /health`, `/api/config`, `/api/cases`, `/api/rules`, `/api/eval`, `POST /api/check`.
- Run: `./run.sh setup && ./run.sh serve`; tests: `./run.sh test`; eval: `./run.sh eval`.
- Rules in this build: 10; labelled cases: 15 (block, needs-info, pass, review).
- Derived from the `genai-solution-architecture-review-gate` project, with clinical-domain rules and cases.

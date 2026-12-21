# legacy-code-evidence-orchestrator

A small agent platform for understanding a legacy benefits-claims codebase. Ask a question in plain English and get an answer whose every claim is tied to a source file and line and checked by code. A planner chooses one of three reusable workflow patterns, a retrieval agent ranks evidence across the repository, a tracer agent calls structured code tools, and a verifier rejects any claim the cited line does not support. The codebase is synthetic: 11 legacy Java files covering claim intake, adjudication, fee schedule, deductible ledger, rule table, eligibility client, coverage cache, remittance writer, adjustment poster and the nightly batch jobs.

## Try it in three minutes

1. Press **Out-of-network penalty & prior auth**. Read the answer, the verified claims (each quoting the code line with its file and line), the agent trace and the ranked evidence. The narration label says whether a model phrased the answer or the built-in template did.
2. Press **Eligibility timeout behaviour**. The tracer finds the retry loop, the caught timeout exception and the fallback to unknown coverage, each tied to its line.
3. Press **Impact: deductible reset at policy year boundary**. The impact-analysis pattern expands callers, callees and shared-state siblings with tools, drafts a change plan, and stops at the human approval gate. While it is pending the plan is a draft only; type a name and press **Approve change plan** to see the hash-chained audit log grow.
4. Press **Procedure 99213: covered and fee**. The table-lookup pattern queries the structured rule and fee tables and cites the exact rows.
5. Press **Unsupported question (refusal)**: nothing in the corpus matches, so the verifier lets no claim through and the page declines to answer instead of inventing one.
6. Under **Offline eval and regression gate**, press **Run eval**, then **Run eval with stale index (simulate regression)**. In the degraded run citations drift off their lines, groundedness, traceability and recall drop below their floors, and the gate fails.

## Why it is built this way

- Code decides, the model only phrases. Retrieval, tool calls, claims, citations and verification are plain TypeScript functions. If a model is reachable through the shared gateway it may rephrase the verified claims; a reply that states any number not in the claims is rejected and the template is shown with a label saying so.
- Reusable patterns, not one-off prompts. Three declarative workflow definitions — retrieve-verify-answer, impact-analysis and table-lookup — run on the same agent implementations, tool registry and verifier. Each step names its agent, its tools and its dependencies.
- Tools over guessing. The tracer calls named tools (`find_symbol`, `find_callers`, `find_callees`, `find_class_methods`, `read_lines`, `search_code`, `lookup_procedure_rule`, `lookup_fee`) and records every call in the trace.
- A claim counts only with a traceable citation. The verifier opens the cited file and line and checks that it exists and contains an anchor token from the claim. Rejected claims are shown with their reasons instead of being hidden.
- Human in the loop for changes. Impact analysis produces a change plan that is not released until a named approver approves or rejects it, and each decision is appended to a SHA-256 hash chain.
- The gate is a test, not a slogan. An offline eval set of golden questions scores groundedness, citation traceability, evidence recall, citation precision and refusal. The degraded run simulates a stale index and the gate must fail on it.

## Run it

```bash
cd projects/legacy-code-evidence-orchestrator
npm install
npm run typecheck
npm test
npm run eval            # exit 1 if the gate fails; add -- --degraded to simulate a regression
npm start               # http://127.0.0.1:8080 (Node 22.18+)
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to switch model narration on. Without it the page shows the deterministic template and labels it. A narrated answer is used only where its wording cannot flip a fact; structured table rows are always quoted by the template.

## Technical details

- **Stack.** TypeScript on Node.js 22 with no runtime dependencies, the Node built-in HTTP server and a single static HTML page. One container, `$PORT` (default 8080), `GET /health`, small memory.
- **Corpus and model (`src/corpus.ts`, `src/model.ts`).** The synthetic Java files are parsed into method and class symbols, line-numbered chunks, structured `ProcedureRule` and `FeeRow` tables, and a call graph (callers and callees).
- **Planner (`src/agents.ts`).** Classifies the question into explain, impact or lookup intent and picks the pattern, the key terms, the procedure code or the target symbol. Target-symbol choice scores method names against the query terms.
- **Retrieval (`src/retrieval.ts`).** Query terms come from tokenised words plus a small phrase dictionary (for example prior auth, out-of-network, times out, fee, deductible reset). Scoring is BM25 over chunks plus a symbol-name boost and, for impact questions, a call-graph adjacency boost, combined in a deterministic rerank. A question whose terms match no chunk returns no hits, which is what drives the refusal path.
- **Agents and tools (`src/agents.ts`, `src/tools.ts`).** `planner-agent`, `retrieval-agent`, `tracer-agent`, `verifier-agent`, `narrator-agent`, `change-plan-agent` and the human approval gate. The tracer builds candidate claims from matching lines inside the top chunks, from a caller site, from the method's terminal `return`, or from structured table lookups; every claim carries anchor tokens and a file:line citation. The verifier checks each citation against the real file and line; only verified claims reach the answer.
- **Patterns and API (`src/orchestrator.ts`, `src/server.ts`).** `GET /health`, `GET /api/meta`, `GET /api/patterns`, `GET /api/eval?mode=degraded` (normal when omitted); `POST /api/ask` with `{question}`; `POST /api/approve` with `{runId, approver, decision}`. Runs live in memory (last 100 kept). Request bodies are capped at 16 KB and questions at 500 characters; HTML is rendered with `textContent` only.
- **Model boundary (`src/llm.ts`).** One call to `{LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 160, visitor id forwarded. The reply is accepted only if every number in it appears in the verified claims and it stays under 600 characters; otherwise the template is shown and the label says the reply was rejected.
- **Eval and gate (`src/eval.ts`).** Golden questions with expected file and token pairs plus one unanswerable question. Floors: groundedness 1.0, traceability 1.0, evidence recall 0.85, citation precision 0.6, refusal 1.0. `--degraded` (or `mode=degraded`) shifts chunk line numbers by 3 while file contents stay real: chunk-based claims fail verification while tool-based lookups still resolve, so groundedness, traceability and recall fall below their floors and the gate exits 1.
- **Limits.** The codebase is synthetic and small, and retrieval is tuned to it. This is a demonstration of agent orchestration, tool use, citation verification and regression gating, not a general-purpose static analyser.

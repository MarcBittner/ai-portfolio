# agent-native-issue-tracker

A small issue tracker where the AI is part of the product instead of a chat box beside it. You type a plain-language report and get a structured issue: title, team, priority, labels, owner and any duplicates. You can also hand an issue to an agent teammate, "Scout", whose work is durable, limited to what it was installed for, and approved by a person before anything changes. All teams, people and issues are invented.

**Live:** https://agent-native-issue-tracker.demo.tanglement.ai

## Try it (about three minutes)

1. Pick *Clear report, known area* and press **Structure it**. Rules fill every field and the duplicate check finds PLAT-101. Press **Create issue**.
2. Pick *Vague report*, tick **Ask the model**, press **Structure it**. The rules cannot place it, so a model is asked for a team code, a priority digit and a short title. Each answer is labelled with the model that gave it and is checked against the workspace; a bad answer is rejected and the field stays open for a person. The model here is a small CPU model, so it is slow and sometimes wrong, which is the point of the checks.
3. Pick *Secret and an instruction in the text*. The box "What a model would see" shows the report after the token and email are removed. The sentence telling the system to mark everything Urgent is flagged and treated as plain data.
4. Under **Agent teammate**, press *Delegate* on PLAT-101, tick *crash after the plan step*, then **Delegate to Scout**. The run stops after step three. Press **Resume run**: the steps already done show one run each and the model is not called again. Press **Approve allowed actions**.
5. Delegate again with *simulate a hijacked model* ticked (a scripted answer, labelled as such). Scout's extra actions, a priority change and a close on other issues, are blocked with a reason. Delegate MOB-301: everything is blocked because Scout is not installed in Mobile.
6. In the evaluation table press **Check gate** on each version. The eager version is blocked for downgrading an urgent report.

## Why it is built this way

- **Fields, not a transcript.** The model returns one value per call (a team code, a digit, a short title). Code validates it against the workspace and only then offers it as a proposal, so a wrong answer costs a click, not a wrong ticket.
- **Rules first, model second.** Clear reports never wait on a model. The model is asked only for what the rules cannot fill, and the page says which fields came from which.
- **Privacy before the call.** Tokens, passwords and email addresses are removed before text can reach a model, and the exact outgoing text is shown.
- **An agent is a teammate with a scope.** Scout has install scopes (which teams), allowed verbs (comment, add label) and a single target issue. The check is code, not a prompt, so a hijacked model cannot widen it. Every applied or blocked action is written to the audit log.
- **Durable runs.** A run is a list of steps, each recorded as done. A crash and resume skips finished steps, so retries never repeat model calls or comments. Applying an approved action is idempotent.
- **A prompt change is an experiment.** Intake rules are scored on 30 labelled reports. A version ships only if it misses no urgent report, routes nothing wrongly and does at least as well as production.

## Technical details

- Stack: TypeScript (strict) on Node 20; GraphQL API on `POST /graphql` (graphql-js, one schema in `src/schema.ts`); plain browser JavaScript front end; per-session in-memory state (a real deployment would use PostgreSQL for issues and a workflow engine such as Temporal for runs; the step table in `src/agent.ts` models that contract). Only runtime dependency: `graphql`.
- `src/extract.ts` rule versions, redaction, similarity; `src/intake.ts` model-assisted intake and draft validation; `src/agent.ts` run steps, policy, approval; `src/eval.ts` labelled set and gate; `src/llm.ts` shared gateway client (`LLM_GATEWAY_URL`, `max_tokens` 4 to 50, temperature 0).
- Duplicate detection is token overlap on stemmed words with a 0.5 threshold, computed in code.
- Without `LLM_GATEWAY_URL` the model checkboxes are disabled and everything else works offline. The tier that answered (for example a small CPU fallback model) is shown with each model-assisted result.
- Tests: `npm test` covers rules, redaction, strict parsing of model answers, invalid-answer rejection, duplicate finding, crash and resume without repeated model calls, scope and verb policy, idempotent approval, GraphQL validation and per-session isolation. `npm run eval` prints per-version numbers and exits non-zero if production fails its gate. Gate: no urgent report missed, no wrong team or priority, at most 30% left for triage, at least as many correct fields as production. The type label is reported but not gated.
- Limits: the labelled set is small and written for this demo; the numbers describe the demo's rules, not a production system. The hijacked-model case is a scripted simulation, since a real model rarely misbehaves on cue.
- Run: `npm ci && npm test && npm run eval && npm run build && npm start` (port from `$PORT`, default 8080). Container: `docker build -t ait . && docker run -p 8080:8080 ait`; `GET /health` returns 200.

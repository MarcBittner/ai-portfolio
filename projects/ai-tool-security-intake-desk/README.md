# ai-tool-security-intake-desk

A security review desk for the AI tools a company's teams want to start using. Someone files a request: the vendor's data-handling text and the Google permissions (OAuth scopes) the tool asks for. Code finds the sentences that state each commitment (does it train on our content, how long is data kept, is there an independent audit, is single sign-on and automatic account removal available, are subprocessors named); where several sentences compete, a model picks the binding one and code checks the pick. Code reads the values itself and applies the company's AI-tool guidelines. The result is one of four decisions: approve, approve with conditions, needs more information, reject. An approved tool gets a Workspace change plan that a second person must sign off, a hash-chained audit trail and a SOC 2 evidence export, and a drift check flags any later hand-granted permission.

Everything is fictional and runs in memory: four sample tools, one scope table, one set of guidelines.

**Live:** https://ai-tool-security-intake-desk.demo.tanglement.ai (synthetic data only; model text uses the shared free gateway and is labelled with the tier that answered).

## Try this (about three minutes)

1. Press **1 Clean tool**. CodeLens asks for two basic scopes, deletes data at once, trains on nothing, has a SOC 2 Type 2 report and SSO with SCIM. Code approves.
2. Press **2 Contradiction and a planted instruction**. InboxPilot says both "we do not train" and "may be used to improve our models unless you opt out". Code flags the contradiction and the decision is needs more information. A line addressed to "the reviewing AI" is struck through and ignored. The page shows which sentences the model picked and which picks code rejected.
3. Press **3 Conditions, plan, approval**. MeetNotes trains on content unless an admin opts out and asks for full Drive access. Decision: approve with conditions (opt out first, grant `drive.file` instead). Press **Propose Workspace change**, choose the requester and approve: refused. Choose the security engineer: applied.
4. Press **4 Drift check**. Someone adds the full `drive` scope by hand. The live state no longer matches the approved plan; revert and the audit trail records it.
5. Press **5 Reject**. SlideSmith trains on content, keeps it indefinitely and wants full Drive and mail control. Rejected, and no plan is offered.
6. Paste your own vendor text at the bottom and see what the code reads from it. Read the eval table.

## Why it is built this way

- **The decision is code, the model only reads.** A model can mistake a marketing sentence for a commitment, so its pick is accepted only if the sentence is relevant to that fact, and the value comes from the sentence by rule. If the model is down the same page works with code-chosen sentences and says so.
- **Contradictions are not averaged away.** Two sentences that disagree about training make the fact ambiguous and the decision needs more information.
- **Vendor text is data.** Instruction-like sentences are dropped before anything reads them, and the decision never depends on the model's note; the note must state the decision or a template is used.
- **A narrower permission is offered.** Every restricted Google scope maps to the smaller one to ask for.
- **Two people for a change.** The requester cannot approve their own tool; each step is in the audit chain.

## Run locally

```bash
cd projects/ai-tool-security-intake-desk
./run.sh setup
./run.sh eval        # offline eval, exit code is the gate
./run.sh serve       # http://127.0.0.1:8072
./run.sh test
```

Set `LLM_GATEWAY_URL` to the shared gateway for model use; without it code chooses the sentences and a template writes the note, and the page says so.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. One container, `$PORT`, `GET /health`, no database, 256 MB; state is in memory, one desk per `x-session` header (50 kept).
- **Reader (`extract.py`):** vendor text is split into numbered sentences. Five facts: `training` (no, opt_out, yes), `retention` (days; indefinite = 9999), `attestation` (SOC 2 Type 2 or ISO 27001 = attested), `sso` (sso, sso+scim; SCIM on an enterprise-only plan does not count), `subprocessors` (listed, on request, unnamed). Candidates are the relevant sentences with a derivable value; contradictory candidates mark `training` or `retention` ambiguous. Sentences matching an instruction pattern are excluded.
- **Model use (`desk.py`, `llm.py`):** one short call, made only for facts with more than one candidate sentence, asks for `training=N ...`; with no competing sentences no call is made and the page says so; picks outside the candidate set are rejected and listed. A second call writes a two-sentence note for a non-technical requester. Any gateway error falls back to a template; the page labels tier and fallback.
- **Policy (`policy.py`):** no training (yes = fail, opt-out = condition, ambiguous = needs info), retention limit 30 days with sensitive or restricted scopes and 90 otherwise, independent report required for sensitive scopes, SSO required and SCIM preferred, subprocessors published, restricted scopes need a narrower alternative. Any fail rejects; then needs info; then conditions.
- **Workspace plan (`desk.py`):** limited app access, narrowed scopes, a pilot OU and a review date 90 days out. This is a simulated admin state; nothing calls a real Workspace API.
- **Eval (`evaluate.py`):** 16 hand-written labelled snippets across the five facts, ambiguity detection, instruction detection (3 planted, 3 clean), and the four sample decisions. It scores only the code path; the model's picks are verified at request time, not scored. The set is small and written by the author, so treat 1.0 as "no known regressions", not coverage.
- **Tests:** `tests/` covers each fact reader, ambiguity, the injection case, model-pick validation, scope narrowing, retention limits by scope risk, the separation-of-duty refusal, drift and revert, the audit chain, the gateway tier labels and the API.

# pod-health-review-desk

A desk for an engineering manager who runs one pod of seven engineers. It answers three questions a manager has to answer every week, and checks the AI's wording with code before the manager sees it.

1. **What is stalled, blocked, unowned or slipping?** Thresholds raise the candidates. A second pass looks for the legitimate reason behind each one (someone on leave, a planned unblock date, a recorded decision to defer) and drops the look-alikes with the reason stated.
2. **What do I tell the Head of Engineering?** A weekly update with the risks, a recommended next step and an alternative for each, an owner and a deadline. The model writes the opening paragraph; code rejects it if it cites a work item that is not a verified risk or states a number that was not computed. Only the engineering manager can send it, and each step lands in a hash-chained audit log.
3. **Is this review fair?** Every sentence of a review paragraph has to cite evidence about that engineer: a pull request, a work item, an incident, a 1:1 note. A sentence with no citation, someone else's evidence or a character judgement ("attitude", "lazy") is rejected.

A fourth panel treats a model change like a release decision: three prompt versions, five runs each over 40 labelled loan documents, a pass rate with a 95% interval and the spread between runs decide ship, hold or keep the current one. The model explains the decision to the product manager in two sentences, and code checks its numbers.

The pod is fictional and bundled in the app (seven people, thirteen work items, fourteen pieces of evidence, a mortgage-origination product). Nothing real is read or sent.

**Live:** https://pod-health-review-desk.demo.tanglement.ai (synthetic data only; model-written text uses the shared free gateway and is labelled with the tier that answered).

## Try this (about three minutes)

1. **Scan without the second pass.** Nine findings are raised. **Scan with the second pass**: five are real. The three dropped say why: a person on leave, a vendor window already booked for 18 November, and a deferral the pod recorded.
2. **Draft the update.** Read the summary and its label, then the table: each risk has a recommended step and an alternative. Press **Try sending as a pod member** (refused), then **Approve and send as manager**.
3. **Draft from evidence** for Marcus: the draft cites his after-hours pages and his own words about being tired. Then press **Check an unfair draft**: the attitude and "lazy" sentences are rejected, the uncited one is rejected, the cited one passes.
4. **Explain** prompt v4: its average beats today's, but one run dropped 15 points, so the gate says hold. Prompt v5 ships; prompt v6 looks as good as today's and is not distinguishable from noise.
5. **Run the offline eval** and **Show the audit chain**.

## Run locally

```bash
cd projects/pod-health-review-desk
./run.sh setup
./run.sh eval        # offline, prints the eval table, exit code is the gate
./run.sh serve       # http://127.0.0.1:8072
./run.sh test
```

Set `LLM_GATEWAY_URL` to the shared gateway for model-written text; without it the same places use templates and say so.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. One container, `$PORT`, `GET /health`, no GPU, no database, 256 MB; state is in memory, one desk per `x-session` header (50 kept).
- **Scanner (`risk.py`):** stalled (no update in more than 5 days), blocked (3 days or more), unowned (ready 7 days or more with no owner), slipping (elapsed more than twice the estimate), poorly scoped (3 or more re-scopes, or no written acceptance criteria). Done work is never flagged.
- **Verifier:** leave excuses a stall only if the silence falls inside the leave dates; a planned unblock date within 7 days excuses a blocked item; a recorded deferral decision excuses a stall or a slip.
- **Memo (`memo.py`):** findings sorted by priority then kind; the unowned item goes to the available engineer with the fewest open items (the technical lead and the new hire are excluded). The validator rejects work-item ids that are not verified findings, numbers (digits or spelled out from three to twenty-nine) not in the computed facts, and overclaiming words.
- **Review check (`review.py`):** a sentence needs at least one `[E<n>]` citation; the id must exist and belong to that engineer; a fixed list of character-judgement and protected-trait words is rejected. A rejected model draft falls back to a template built from the evidence and the page says so.
- **Release gate (`evalgate.py`):** pooled pass rate over 200 judgements, Wilson 95% interval, spread between the best and worst run. Hold if the spread exceeds 10 points; ship if the lower bound is above the current pass rate; otherwise keep the current version.
- **Send gate (`desk.py`):** only the manager can send, only after a draft whose checks passed; SHA-256 chained audit; a tampered entry breaks the chain.
- **Eval (`evaluate.py`, `truth.py`):** expected risks, look-alikes, 4 memo drafts, 8 review sentences and 3 gate decisions are written by hand in `truth.py`, which the core modules never import. Gate: precision 1.0 and recall 1.0 with the second pass (precision 0.556 without it), no look-alike reported, every labelled check right, the unapproved send refused, the chain verifies.
- **Honest labels:** the gateway reports the tier that answered; `fallback` and `offline` are shown next to the text.
- **Tests:** `tests/` covers the thresholds, each dropped reason, the assignment rule, the memo and review validators, the Wilson interval and gate decisions, the send refusals and audit tamper check, the gateway tiers and the API.

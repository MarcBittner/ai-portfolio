# Product security review workbench

Reads a design document the way a product security reviewer would. It lists the threats the design touches, says which ones the text leaves open, quotes the sentence that triggered each one, and points to a single reference fix. It then triages a batch of bug-bounty reports: severity is computed (and compared with what the reporter claimed), duplicates and thin reports are separated, and when the same class of bug shows up in several services the answer is one systemic fix rather than three tickets.

Live demo: https://product-security-review-workbench.demo.tanglement.ai

Everything is synthetic: twelve short design descriptions and seventeen bug reports for a fictional freight platform (shipments, customs documents, partner portals, rate exports).

## Try it (about 3 minutes)

1. On **Design review** press **Review the first sample**. It is a feature that shares customs documents by public link with sequential shipment ids. Four threats are open (object-level access, untrusted document parsing, public enumeration, personal identifiers), each with the triggering sentence and the paved-road fix. The review tier is "staff-led" because a high-severity gap is reachable from outside.
2. Pick **Carrier status webhooks** in the list and press Review. Every triggered threat has a control stated in the text, the page quotes it, and the tier drops to self-serve.
3. Paste your own paragraph and review it.
4. On **Bounty triage** press **Triage the 17 reports**. Click the cross-customer export report: it is critical although the reporter said high, and the page shows the points behind the number. Click the two duplicates and the report with no steps. At the top, three object-access reports from three services are grouped as one systemic class with a single fix.
5. On **Eval** read per-threat precision and recall, the dev/holdout split and the regression gate.
6. Tick **write the summary with the model** and run a review or the triage again. The page shows which model tier answered. Code rejects a summary that cites a gap or report that does not exist, or states a number it did not compute.

## Why it is built this way

- **Code decides, the model narrates.** Threat triggers, stated controls, risk score, review tier, severity, duplicates and systemic classes are plain tested code. The model only writes the short summary, and its output is checked against the computed facts. With no model at all the page and the eval are identical.
- **Quote the evidence.** A gap is a threat whose trigger sentence is in the text and whose control sentence is not. Both sentences are shown, so a reviewer can disagree with the rule instead of with a score.
- **Systemic classes over individual findings.** Each threat class maps to one reference implementation (the "paved road"). Three reports of the same class across services become one change to a shared library.
- **Measured, not asserted.** A labelled set drives a one-command eval and a regression gate against a recorded baseline.

What it does not do: read real design documents or tickets, run a scanner against code, or replace a reviewer. Rules are keyword patterns, so a design that describes a control in unusual words will show a false gap. The sets are small (12 designs, 17 reports); the numbers show the method.

Eval honesty: the first run scored 92.9% precision and recall on designs (66.7% on the holdout split) and 82.4% / 70.6% / 64.7% on report class, severity and status. The misses were real rule gaps (an invite phrase, a lookup phrase, a "changing the id" phrase, a missing-steps ordering). They were fixed once and the holdout was not kept clean after that, which the Eval page says. The reporter-claimed severity matches the labels on 58.8% of reports; the computed one on 100% of this set, which is a property of a small hand-labelled set and not a general claim.

## Run it

```
pip install -e ".[dev]"
uvicorn psrw.api:app --port 8080       # http://localhost:8080
python -m psrw.evaluation              # offline eval and gate (exit 1 if the gate fails)
pytest -q
```

Set `LLM_GATEWAY_URL` to enable the model summary.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database, no other dependencies. State is in memory.
- **Threat library:** `src/psrw/data/threats.json`, 15 threats with STRIDE category, severity, trigger patterns, control patterns and a paved-road fix. Triggers and controls are matched per sentence (`review.review`), so the evidence is always a quotable sentence.
- **Tier:** score is 6 (high) or 3 (medium) per open gap plus 2 if the text names an external party and 2 if it names sensitive data. Tier 1 if a high-severity gap is externally reachable or the score is 12 or more; Tier 2 if any gap remains; Tier 3 otherwise.
- **Triage:** class by ordered keyword rules; severity points = class base plus modifiers (reaches other customers +2, no login +1, personal or financial data +1, data leaves the platform +1, needs the victim or self-only -2); bands 9+ critical, 7-8 high, 4-6 medium, else low. Duplicate = same class and same normalised endpoint as an earlier report or a known issue. Needs-info = no recognised class, or fewer than two of four reproducibility checks on a non-low report. Systemic = three or more non-duplicate reports of one class across two or more services.
- **Model path:** `gateway.py` calls the shared gateway chat endpoint with the visitor address for rate limiting. Narration checks: every `[T..]` or `[R..]` id must belong to the computed set and no other digits may appear. A rejected summary is shown as rejected and the code-written one stays. Offline-tier answers are labelled and not used.
- **Eval:** `python -m psrw.evaluation` prints design precision and recall (overall, per split, per threat) and report class, severity, status and duplicate metrics, and fails if any metric drops below `data/eval_baseline.json`.
- **Deploy:** Dockerfile, `$PORT`, `GET /health`, 256 MB.

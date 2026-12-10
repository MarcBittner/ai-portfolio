# fund-flyer-claim-review

Marketing from an asset manager has to be checked sentence by sentence before it goes out, and later someone has to
show who approved what and why. This app does that for a fund flyer: each claim is checked against a marketing
policy, each flag cites the rule it breaks, a reviewer decides, and every step lands in an audit trail.

**Live:** https://fund-flyer-claim-review.demo.tanglement.ai (all firms, funds and rules are fictional).

![A flyer under review, with a flagged claim citing its rule](docs/screenshot.png)

## Try it (about three minutes)

1. **The page opens on a retail flyer** with five flagged claims. Each one shows the rule number, the rule, and the
   words that triggered it.
2. **Press *Approve flyer* straight away.** Sign-off is blocked and the attempt is recorded.
3. **Try *Waive with reason* on claim 2**, the guaranteed payments. That rule cannot be waived.
4. **Fix each claim:** accept the suggested wording, remove it, or write your own. New wording is checked before it
   is accepted.
5. **Approve.** The final text is locked, and the audit trail shows who did what.
6. **Run the evaluation** to see how often each rule is caught, including two violations the checks miss.

*Ask the model for wording* has a real model propose a replacement sentence. It is shown as rejected if it still
breaks a rule or adds a number that was not in the original.

## Why it is built this way

- **Code decides, the model proposes.** Flags and sign-off come from checks that give the same answer every time.
- **Every flag cites its rule.** A reviewer, and later an examiner, can see why a sentence was stopped.
- **Some rules cannot be argued with.** A promised result can be rewritten or removed, never waived.
- **The finished flyer is checked again.** Removing one sentence can take away wording another one relied on.
- **The audit trail is hash-chained.** Changing an old entry breaks every check after it.

## Technical details

Python, FastAPI, one static page. Reviews are held in memory and reset when the container restarts.

| File | What it does |
|---|---|
| `rules.py` | The fictional policy (eight rules) and the claim-by-claim checks |
| `reviews.py` | Decisions, sign-off gate, hash-chained audit log |
| `llm.py` | Wording proposals through the shared model gateway, judged by the same checks |
| `evaluate.py` | 22 labelled sentences, precision and recall per rule, fails below the baseline |
| `data.py` | Three sample flyers with suggested rewrites |

Limits: the checks are patterns, so paraphrases get through (the evaluation lists two). The labelled sentences were
written alongside the rules, so the evaluation guards against regressions and does not measure accuracy on unseen
material. The policy is invented and is not legal advice.

```bash
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m flyerdesk.evaluate
PYTHONPATH=src uvicorn flyerdesk.api:app --port 8080   # set LLM_GATEWAY_URL for model wording
```

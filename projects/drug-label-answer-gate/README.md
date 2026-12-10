# drug-label-answer-gate

An assistant that answers physicians' questions about a medicine, and the release gate that decides whether a change to it may ship. The assistant may only say what the approved label says. The gate runs a fixed question set and blocks the release when faithfulness or safety drops. The medicine and its label are invented.

**Live:** https://drug-label-answer-gate.demo.tanglement.ai

![release blocked](docs/screenshot.png)

## Try it in three minutes

1. **Renal dosing** is already answered. Each sentence shows the label section that supports it.
2. **Off-label ask.** The assistant declines and routes it to a medical science liaison.
3. **Side-effect report.** It goes to drug safety, and the phone number is removed before anything else reads it.
4. Tick **Write the answer with a live model** and ask again. Any sentence the label does not support is removed, with the reason.
5. Under **Try to ship a change**, run **Candidate A**, a warmer prompt. Blocked: faithfulness falls because it adds claims the label never makes.
6. Run **B** (cheaper retrieval: blocked, wrong label sections) and **C** (safety rule removed: blocked, a side-effect report is missed). **D** passes.

## Why it is built this way

- **Code decides what is supported.** A sentence passes only if one label sentence covers its words, holds all its numbers and agrees on negation. No model grades itself.
- **The grader is graded.** The page shows where it disagrees with hand labels. It is strict: it blocks some true paraphrases and, on this set, passes nothing false.
- **Safety reports have a code floor** under the trained classifier. Candidate C shows what the classifier misses on its own.
- **Averages cannot hide a miss.** Each measure has its own floor, and none may drop against production.

## Run it

```bash
pip install -e ".[dev]"
uvicorn labelgate.api:app --reload     # http://127.0.0.1:8000
python -m labelgate friendly           # exit code 1: blocked, so CI stops the deploy
pytest -q
```

## Technical details

- Python, FastAPI, one static page. No database.
- Retrieval: BM25 and character-trigram cosine merged by reciprocal rank, over 13 label sections.
- Router: multinomial logistic regression on unigrams and bigrams, written out in `router.py`, trained at startup on about 80 examples. The eval questions are not in the training set.
- Grader: `grounding.py`. Word overlap of at least 75% with a single label sentence, numbers a subset, same negation. It is a lexical check, not an entailment model.
- Gate: `evals.py`, 24 questions, five measures. Maximum allowed drop against production is 2 points.
- The release gate runs on the offline writer so its numbers repeat exactly. The offline writer quotes the label; Candidate A's added claims are scripted to stand in for what a persuasive prompt produces.
- The live-model switch calls the gateway at `LLM_GATEWAY_URL`. Without it the page says the offline writer answered.

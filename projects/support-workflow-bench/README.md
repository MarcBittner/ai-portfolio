# Support workflow bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://support-workflow-bench-demo.tanglement.dev)

Automating a support process that still has open questions only makes its gaps faster. This
bench maps four support processes, keeps a process with a person until its questions are
answered, tests the result on labelled tickets, and writes the process note and trigger rules.

**Live demo: [support-workflow-bench-demo.tanglement.dev](https://support-workflow-bench-demo.tanglement.dev)**

![The bench: four support processes, each with one open question](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/support-workflow-bench/docs/main.webp)

All customers, tickets and numbers are invented. No model is called and no help desk is
connected: drafts come from templates and three help articles.

## Try it

1. Press **Use the careful answer everywhere**.
2. Pick **Lost access**, press **Run ticket**, type a name, press **Approve and send**.
3. Press **Run the test tickets**: the result is Go.
4. Choose a looser answer to any question and run them again: the result is No go, with the tickets that would have gone out.

## What it does

| Part | What it does |
|---|---|
| Process map | Goal, steps, exception and decision for each process |
| Redaction | Removes email, phone, ORCID and card numbers before classification |
| Routing | Keyword rules; hard stops for legal, security, instruction-like and third-party messages |
| Human review | A held reply needs a named person |
| Test | Right handling per process, and every ticket handled more freely than allowed |
| Export | Plain-language note and trigger rules |

Limits: the labelled tickets were written together with the rules, so they check intent, not
accuracy on real tickets. Keyword matching misses other wordings and other languages.

## Run it

```
pip install -e ".[dev]"
uvicorn bench.api:app --app-dir src --port 8080
pytest
```

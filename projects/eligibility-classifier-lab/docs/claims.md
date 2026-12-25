# Claims

- "The gate does not use the model." | src/eligibility_lab/evaluate.py:61 | read run() and gate(); ran eval with no gateway
- "It compares a candidate's answers with the human labels and with the current classifier." | src/eligibility_lab/api.py:80 | ran all three in the browser
- "The limit: it reports a verdict and deploys nothing." | src/eligibility_lab/evaluate.py:111 | read gate(): it returns a dict
- "Code turns a model reply into a label." | src/eligibility_lab/llmclf.py:45 | fake gateway replies
- "Three rules are offered, and code looks for one of their ids near the start of the reply." | src/eligibility_lab/llmclf.py:73 | read the slice; fake reply "Not R3, not R99" gave R3
- "Two different offered ids there cancel each other." | src/eligibility_lab/llmclf.py:46 | read parse_rule
- "The limit: the words around the id are ignored, so \"Not R3\" is read as R3." | src/eligibility_lab/llmclf.py:46 | same call
- "Some replies of the wrong shape give a server error, and calibration can stay at running." | src/eligibility_lab/llmclf.py:81 | replies [1] and content null gave HTTP 500; calibration stayed running with 0 done
- "A wrong approval is counted on its own." | src/eligibility_lab/evaluate.py:132 | eval of retrieval-v2-wide: blocked with higher accuracy
- "A candidate is blocked for more than one in a product group or more than 10% overall, even when its accuracy rose." | src/eligibility_lab/evaluate.py:135 | same run
- "A pinned mistake is scored again." | src/eligibility_lab/store.py:63 | pinned two cases: 82 cases on the next run
- "The limit: the command line reads the base set alone, without pinned cases." | src/eligibility_lab/cli.py:17 | read build_report
- "With no pinned cases it is 83.8% accurate, approves 8 of 27 excluded products and is blocked." | src/eligibility_lab/static/index.html:184 | browser with an empty database: 83.8%, 8 / 27, BLOCKED
- "80 products in four groups: nutrition, fitness, sleep and environment." | src/eligibility_lab/data.py:1 | tests check the shape
- "Calibration: a model counts as trusted at 75% agreement." | src/eligibility_lab/evaluate.py:19 | read min_judge_agreement 0.75

## Not run

- The live address is refused by this session's network. The Try it steps were run in a browser against a local server.
- No real model gateway was used; a local stand-in sent the replies. The Docker image was not built.

## Pictures

Pending. Not taken by me.

## Unsure

Nothing kept that I could not check.

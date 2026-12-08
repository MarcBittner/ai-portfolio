# ai-transformation-scoping-agent

The first week of an AI engagement, as a working tool. A customer describes how its work gets done; the agent finds where AI would change the outcome, ranks the options, builds a prototype for the best one, refuses to call it ready until it passes a gate on messages it has not seen, and says how many hours a week it saves.

**Live:** https://scoping-agent.demo.tanglement.ai · Everything is synthetic: three fictional customers, generated messages.

## Try this (about 3 minutes)

1. Press **1. Ridgeway: where should AI start?** Four process write-ups are read into numbers (volume, minutes, exception rate, and whether the rules are written down, there is labelled history, an API exists, judgement is involved, the data is regulated). Hover a flag to see the sentence it came from. The biggest time sink, rate quotes, is *not* the pick: it depends on judgement and has no history. The pick is the supplier invoice inbox. The prototype is a message router that sends each message to the right queue; it is marked READY only after it passes the gate on 240 held-out messages, and the page shows hours before and after.
2. Press **2. Pinecrest: the prototype is blocked, why?** Same flow, different result: BLOCKED. A supplier portal changed its message format after the training export was taken. The diagnosis names the channel, shows the words the model has never seen, and proposes the fix.
3. Press **3. Apply the fix and re-check.** The fix is 40 newly labelled messages from the new channel. The gate is run again on the same held-out messages and passes.
4. In section 3, click an example message and press **Route it**. Try a message from the new channel before and after the fix: before, it goes to a person.
5. Press **4. Show the eval**: reading the write-ups, choosing where to start against a "most hours" baseline, the gate, and diagnosis under injected drift.

Tick the optional box to let a free hosted model word the recommendation and suggest labels for messages the router will not touch. The page says which model answered and discards answers that fail the checks.

## Why it is built this way

- **Code decides, the model helps.** Facts come from the text by rules, each with its source sentence. Ranking, the gate, the diagnosis and the hours are plain tested code. A model's sentence is kept only if it contains the recommended name and the computed number; its label suggestions go to a person's queue as hints and are never routed automatically.
- **The most hours is the wrong question.** The score multiplies hours by the chance the work can actually be automated. The eval compares it with the "most hours" pick.
- **Nothing is ready without a gate.** Precision of automated routes, share routed without a person, the worst single channel, and how many human-only messages (complaints, urgent referrals, fraud tips) slipped into an automated queue.
- **The impact is measured, and stated with its formula.** Hours after go-live use the measured precision and its conservative bound, including time for spot checks and for fixing wrong routes.

## Run locally

```bash
cd projects/ai-transformation-scoping-agent
./run.sh setup
./run.sh serve     # http://127.0.0.1:8051
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; static page, no build step; in-memory data, no database. `Dockerfile`, serves on `$PORT`, `GET /health`, 256 MB.
- `data.py`: three customers, twelve process write-ups with hand-written truth, and seeded message generators per channel (email, portal, phone note, OCR with noise, and a coded portal format). Train, held-out and fix-batch splits are generated separately; the new channel exists only in the held-out set and the fix batch.
- `extract.py`: regex extraction of volume (normalised to a week), minutes, exception percent, and five flags with negation handling ("no API", "nothing is written down"); every value carries its sentence and is checked to appear in it.
- `score.py`: expected hours = manual hours x (1 - exception rate) x feasibility, feasibility weights 0.30 history, 0.25 written rules, 0.20 API, 0.15 not judgement, 0.10 not regulated. Risks and first-week tasks derived from the same facts and the stakeholder notes.
- `prototype.py`: multinomial naive Bayes over word unigrams and bigrams. A message is routed automatically only if its class is automatable, at least half its words were seen in training, and the margin over the runner-up clears a threshold tuned on a development slice for 97% precision; a human-only runner-up demands four times the margin. Gate: precision >= 0.95, routed without a person >= 0.65, worst channel >= 0.40, human-only auto-routed <= 10%. Diagnosis: a channel whose automated share is under half the median of the others is input drift, with its unseen words; otherwise the largest confusion pair. Wilson lower bound on precision. Impact formula is returned with the numbers.
- `assist.py`, `llm.py`: shared gateway client (`LLM_GATEWAY_URL`, visitor id forwarded). Three abstained messages at most go to the model per click; a 429 stops further calls; offline-tier replies are discarded; the small-model label is shown.
- `evaluate.py`: extraction against the hand-written truth (12 write-ups) and against 3 differently phrased write-ups; ranking 3/3 against a most-hours baseline; four gate cases; nine fault injections (a channel's messages re-encoded in an unseen format), each must fail the gate and be diagnosed to the right channel. The write-ups, rules and generator were authored together, so this is a regression guard, not a benchmark; synthetic messages are cleaner than a real export.
- Limits: classification of short messages only; the prototype does not call the customer's systems; no authentication or tenant isolation, since all data is fictional and read-only.

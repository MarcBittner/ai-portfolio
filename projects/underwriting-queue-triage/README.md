# Underwriting queue triage

An underwriter starts the day with a stack of commercial property submissions. An agent sorts them, says which can be quoted, which need a senior underwriter and which are outside appetite, and shows the guideline behind each call. A fast wrong answer prices a risk badly, so the same page also shows how a change to the agent is stopped before it ships.

Live: https://underwriting-queue-triage.demo.tanglement.ai (all accounts and guidelines are fictional)

![screenshot](docs/screenshot.png)

## Try it (about 3 minutes)

1. The queue is already sorted, with business that can be quoted at the top.
2. **Northgate Cold Storage** is open. It looks like a great account, but writing it would push one county past its limit. The trace shows each check and the rule it cites.
3. Press **Write the underwriter note**. A model words it; code throws the draft out if it cites a rule no check raised, leaves out the figure a check measured or states a number that is not in the file.
4. Open **Pinecrest Lodge** and press **quote**. It is not recorded until you give a reason.
5. Under **Ship a change to the agent?**, try the three changes. One is safe. The two that make the agent faster also make it wrong, and the release is blocked with the accounts named.

## Why it is built this way

- Code makes the decision. The model only words it, so a clever broker email cannot move a call (one sample tries).
- Missing information is its own answer. The agent does not fill the gap with the broker's word.
- A team can change the agent quickly because every change replays the same hand-labelled accounts first.
- It still works when no model answers, and the page says which one did.

## Run it

```
pip install -e ".[dev]"
uvicorn uw_triage.api:app --port 8080
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page. No database; state is not kept between requests.
- `rules.py`: seven guideline checks, each emitting a trace step and, when it fires, a cited finding. The strictest finding sets the decision.
- `note.py`: model note through an OpenAI-compatible gateway (`LLM_GATEWAY_URL`), validated for rule ids, measured and unknown numbers, the stated decision and approval wording. A template is used otherwise.
- `gate.py`: replays the queue under a candidate version against labels written from the guideline text. Any wrong call blocks; results are reported per decision class.
- Ten accounts is enough to show the mechanism, not to measure accuracy.

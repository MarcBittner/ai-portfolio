# Broker submission desk

A commercial insurance broker gets a rambling email with an application form attached. This turns it into checked data, compares the quotes that come back and finds carriers that will write the risk.

A language model proposes values. Code decides whether to believe them: every value needs a line from the document behind it, disagreements go to a person, and nothing reaches the system of record while a question is open.

Live: https://broker-submission-desk.demo.tanglement.ai (all businesses and carriers are fictional)

## Try it (about 3 minutes)

1. Press **Extract fields** on the bakery sample. The email and the attached form state different annual sales, so revenue is marked as a conflict.
2. Press **Send to the agency system**. It is blocked. Pick one revenue figure and send again.
3. Switch to the thin email. Missing fields stay blank.
4. **Compare three quotes.** The cheapest one excludes a coverage the client needs. **Draft the client note** has the model word it, and the draft is thrown out if it states a number no quote contains.
5. **Search appetite** for the roofing contractor. Each carrier gets a verdict, a reason and the guideline it came from.
6. **Run the eval** to see per-field results, including what the rules miss.

## Why it is built this way

- A wrong figure on a submission becomes a wrong quote, so a blank is better than a guess.
- What changes from one customer to the next (fields, requirements, carrier guidelines) is data. The checks stay the same.
- It still works when no model answers, and the page says which model did.

## Run it

```
pip install -e ".[dev]"
uvicorn submission_desk.api:app --port 8080
pytest -q
python -m submission_desk.evaluate
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible chat endpoint to add the model path.

## Technical details

- Python 3.11, FastAPI, one static page, no database.
- `extract.py`: typed patterns and a model each propose values. A model line is kept only if its quote appears in the document and supports the value, or the rules found the same value in the document (the rules' quote is then shown and labelled). Agreement or a rules match is accepted, a model-only value needs review, different values are a conflict.
- `quotes.py`: gaps against the requirement are computed in code. The model note is rejected if it states an unknown dollar amount, drops the recommended carrier or recommends another.
- `appetite.py`: cosine similarity over character n-gram TF-IDF vectors, then state, revenue and loss rules. These are lexical vectors, not a learned embedding model; swapping one in changes only `_vec`.
- `evaluate.py`: scores the rules path on six small labelled documents and fails below the gate. It does not measure the model path, and six documents written for the demo say nothing about accuracy on real submissions.
- Inputs are plain text. PDF and scanned-form reading is not included.

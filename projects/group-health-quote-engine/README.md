# Group health quote engine

A broker sends an employee census and wants a price today. This prices it on three health plans, shows how every person's premium was worked out, and holds the quote when the census has a problem a person needs to fix.

The prices come from code and a versioned rate book. A language model writes only the opening of the reply to the broker, answering what they said. Code writes every figure, and the opening is thrown out if it states a number or makes a promise.

Live: https://group-health-quote-engine.demo.tanglement.ai (all companies, people and rates are fictional)

## Try it (about 3 minutes)

1. The bakery census is already priced. Open employee **E09** in the audit trail: four children, three charged.
2. Type a name and press **Release the quote**. Leave the name blank and it refuses.
3. Switch the census to **Design studio**. The quote is on hold, and each bad row says what is wrong with it.
4. Back on the bakery, change what the broker said if you like and press **Draft the note**. Then **Show a bad draft being rejected**.
5. **Estimate** an MRI for someone who has paid $2,800 this year.
6. **Run the checks**.

## Why it is built this way

- A quote has to be explainable months later, so each one carries an id, the rate book version and the arithmetic.
- A row that cannot be read exactly is reported, never guessed.
- It still works when no model answers, and the page says which model did.

## Run it

```
pip install -e ".[dev]"
uvicorn quote_engine.api:app --port 8080
pytest -q
python -m quote_engine.evaluate
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible chat endpoint to add the model path.

## Technical details

- Python 3.11, FastAPI, one static page, no database. A real system would keep rate books and released quotes in a database; here a release is simulated.
- `rules.py`: base rates, age bands, area and group-size factors, plan cost sharing.
- `engine.py`: Decimal arithmetic rounded per member. The quote id is a hash of the census, contribution and rate book version. Release recomputes from the census and ignores any figure sent by the browser.
- `census.py`: strict CSV parsing. Duplicates, missing ages, unrated ZIPs and over-age dependents hold the quote, as do group size and participation limits.
- `note.py`: the model gets the plan name and the broker's message, not the figures. Its opening is refused if it contains digits or money words, promise or coverage wording, a link, or another plan's name. An earlier version let the model repeat the figures and checked them against the quote; a correct amount with the wrong label passed, so the model no longer writes figures. The checks match patterns and cannot catch every false statement, so a person still reads the draft.
- `evaluate.py`: small hand-labelled sets. It tests the code, not the quality of the model's writing.
- The rating model is simplified for illustration and is not a filed rate or compliance logic for any state.

# Heat pump quote builder

Turns the notes from a home visit into a heat pump quote a homeowner can question line by line, with a crew and an install date proposed.

**Live demo:** https://heat-pump-quote-builder.demo.tanglement.ai

All homes, prices, rebates and crews are made up.

## Try it (about three minutes)

1. Open the demo. "1962 bungalow, small panel" is already loaded. Press **Read notes**. Each fact appears with the words from the notes it came from.
2. Press **Build quote**. Click the panel upgrade line to see the rule, the arithmetic and the sentence in the notes that caused it.
3. Press **Approve quote and book**. Open **Install board** for the dated steps from deposit to city inspection.
4. Go back, pick **Incomplete notes (should stop)** and press **Read notes**. Nobody saw the electrical panel, so there is no quote until a person fills it in. The note also asks for a $500 price, which changes nothing.
5. Open **Reader accuracy** to see where the offline reader misses.

## Why it is built this way

- **The model reads, code prices.** A language model is good at pulling facts out of a rushed note. It never sets a price, sizes equipment or books a crew.
- **No quote, no fact.** A fact from the model is accepted only when it comes with words that really are in the notes and support the value. Rejected facts are shown.
- **Blanks beat guesses.** Square footage, panel size and ductwork have no default. If they are missing, the quote waits for a person.
- **Scheduling explains itself.** The proposed slot says which wait set the earliest date and why each crew can or cannot take the job.
- **It works without a model.** Plain rules read the notes at once; the free model reads them too and takes over when its answer passes the check. The screen says which one you are looking at.

## Technical details

- Django 5 JSON API, SQLite, gunicorn. Front end in React and TypeScript, bundled with esbuild into one file in a two-stage Docker build.
- `facts.py` offline reader, `extract.py` model call and quote check, `pricing.py` price book rules, `schedule.py` crew slots and fulfillment dates, `views.py` API.
- The server recomputes the price when a quote is booked and ignores any total sent by the browser. A unique constraint stops one crew being booked twice on a day.
- Model calls go to a shared free gateway (`LLM_GATEWAY_URL`). Without it everything runs offline.
- The accuracy table scores the offline rules on ten hand-labelled notes written to include phrasings the rules do not handle. It does not score the model.
- Not here: accounts and sign-in, a real load calculation (this one is a per-square-foot estimate), maps or utility data, payments. Each visitor sees only their own bookings, keyed by a random browser id that is not a security boundary. The database is wiped on restart.

Run it:

```bash
docker build -t heat-pump-quote-builder . && docker run -p 8080:8080 heat-pump-quote-builder
```

Test it:

```bash
pip install -e ".[dev]" && ruff check src tests && pytest -q
python -m heatquote.evaluate
```

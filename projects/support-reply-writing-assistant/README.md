# support-reply-writing-assistant

![Support reply writing assistant](docs/screenshot.png)

A support agent types a reply. The assistant finishes their phrases, fixes spelling, tone and risky promises, and can ask a language model for more. The same small API serves a web dashboard and a browser extension that works in any reply box. Email addresses, card numbers and phone numbers are removed before a model sees anything.

**Live:** https://support-reply-writing-assistant.demo.tanglement.ai · all tickets are fictional.

## Try this (about three minutes)

1. **Charged twice.** Press "Check reply". Typos, a guarantee support cannot back and a vague promise come up as suggestions. Accept or dismiss each one and watch the dashboard count it.
2. **What a model is allowed to see.** The same reply appears with the email address and card number replaced by placeholders.
3. **Third time asking.** The draft blames the customer. The suggestions soften it.
4. **Write from scratch.** Type `Thanks for reach` and press Tab a few times.
5. **Ask the language model.** It proposes more edits. Code checks each one before you see it, and shows the ones it blocked.
6. **Run the bad answer.** An invented refund promise, an invented number, a misquote and a dropped placeholder are all blocked.
7. **Should this ship?** Two autocomplete changes are replayed against replies they never saw. The one that guesses longer saves plenty of typing but is usually wrong, so it is blocked.

## Add it to your browser

Download `/extension.zip` from the live site, unzip it, open `chrome://extensions`, turn on Developer mode, choose "Load unpacked" and pick the folder. Click into any multi-line text box.

## Why it is built this way

- Suggestions have to appear while someone types, so autocomplete and the common fixes run locally in milliseconds. The model is only called when asked.
- A support reply is a statement from the company. A model edit that adds a promise, a number or a link is dropped.
- Customer data should not leave to a model that does not need it.
- One script powers both the dashboard and the extension, so they cannot drift apart.
- A change to suggestions ships on measured results, not on a demo that looked good.

## Run it locally

```bash
cd projects/support-reply-writing-assistant
pip install -e ".[dev]"
PYTHONPATH=src uvicorn assist.api:app --port 8080
PYTHONPATH=src python -m assist.evaluate      # exits 1 if the shipped model fails the gate
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on the language model. Everything else works without it. To point the extension at a local server, change `DEFAULT_API` in `src/assist/static/extension/content.js`.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, a Manifest V3 extension in plain JavaScript. 256 MB container, `GET /health`, `$PORT`.
- **API:** `POST /v1/complete`, `/v1/edits`, `/v1/model-edits`, `/v1/feedback`, `GET /v1/stats`; interactive docs at `/docs`.
- **Autocomplete** (`complete.py`): a word n-gram model (up to four words of context, two words per suggestion) trained on a small set of sample replies. It stays quiet below 60% confidence.
- **Instant fixes** (`rules.py`): pattern lists for spelling, grammar, tone and promises.
- **Redaction** (`redact.py`): email, Luhn-valid card numbers, US phone and social security numbers. Names are not detected.
- **Model checks** (`model_edits.py`): an edit must quote the reply exactly and may not add numbers, links or promises, or touch a placeholder.
- **Eval** (`evaluate.py`): keystroke replay on held-out replies. The corpus is small and written for this demo, so the numbers show how the gate works, not accuracy on real tickets.
- **Limits:** the dashboard is kept in memory and clears on restart; no accounts or API keys.

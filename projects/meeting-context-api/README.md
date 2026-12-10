# Meeting context API

Turns a conversation transcript into decisions and action items that software can act on. Every item points at the line that proves it, and speaker names can be redacted before anything is stored.

**Live demo:** https://meeting-context-api.demo.tanglement.ai

![The demo: decisions and action items beside the source transcript](docs/screenshot.png)

## Try it (three minutes)

1. The "Hardware stand-up" sample is already loaded. Press **Extract**. You get the decisions and who owes what by when.
2. Press any **line N** button to see the sentence behind that item.
3. Pick "Pilot customer call", tick **redact speaker names**, press **Extract**. Names, the email address and the phone number are gone from the stored transcript.
4. Pick "Brainstorm with no decision". The answer is that nothing was decided, with the open questions listed.
5. Press **Run the eval** to see what it gets right and where it misses.

## Why it is built this way

- A wrong action item is worse than a missing one, so nothing is shown without a source line.
- A suggestion is not a decision. "I think we should" and "what if" never become decisions.
- Conversations are sensitive. Redaction runs first, so neither the database nor the model sees the names.
- The model can only add items, and code checks each one against the line it cites. If the model is down, the rules still answer.

## Run it

```bash
./run.sh setup
./run.sh serve   # http://127.0.0.1:8153
./run.sh test
./run.sh eval
```

## Technical details

| Endpoint | Does |
|---|---|
| `POST /v1/transcripts` | Parse, optionally redact, extract, store. The same upload twice returns the first record. |
| `GET /v1/transcripts/{id}` | Stored lines, decisions and action items. |
| `GET /v1/action-items?owner=&status=` | Action items across a workspace. |
| `PATCH /v1/action-items/{id}` | Mark open or done. |
| `GET /api/metrics` | Request counts, latency percentiles, extraction source, rejected model items. |
| `GET /docs` | OpenAPI reference. |

- **Stack:** Python 3.11, FastAPI, SQLite, a single HTML page with no build step, one container.
- **Data model:** `transcripts` own `lines` and `items`. A unique key on workspace and content hash makes uploads idempotent.
- **Access:** every `/v1` call needs an `x-workspace-key` header. Only its hash is stored, and every query filters on it, so another key gets 404.
- **Extraction:** `extract.py` runs pattern rules, then asks a model through a shared gateway (`LLM_GATEWAY_URL`). A model item is dropped if its line does not exist, if the line does not support its wording, or if the line is a question or suggestion.
- **Redaction:** speaker labels, other first names from a fixed list, email addresses and phone numbers. A name that is neither a speaker nor on the list is not caught; a production version would add a name-recognition model.
- **Eval:** `evalset.py` labels the line numbers that hold decisions and tasks. The core set was written alongside the rules and fails the build below 0.9 precision or recall per class. The hard set is indirect phrasing the rules miss, and is reported as is.
- **Limits:** English only, 300 lines per upload, in-memory storage that resets on restart.

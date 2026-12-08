# AI data lineage and policy demo

Follow a piece of sensitive data from where it lives to an AI chat box or an agent's tool call, decide **allow, warn or block**, and get an explanation a buyer can repeat. Every name and number in it is made up.

**Live demo:** https://ai-data-exfiltration-lineage-demo.demo.tanglement.ai

![The lineage view for a customer list retyped as a summary](docs/screenshot.png)

## What it shows

Most data-protection tools read the text being pasted. That fails in two ways with AI: the text has been rewritten so no pattern is left (a summary, renamed variables), and harmless text looks sensitive (a test card number, a press release). This demo tracks where the data came from instead, then applies a policy that knows which AI tools the company approved and which agent tool calls leave the company.

It covers one customer story in one narrative: data posture (what the source is), endpoint lineage on Windows, macOS and Linux (what happened on the way), AI security (where it is going, including MCP tool calls an agent makes), and an insider-risk signal that turns a warning into a block.

## Try it in three minutes

1. Open the live page. A case is already loaded: a customer list retyped as a short summary. The chain shows the label surviving every step. The lineage-aware control blocks it. The content-only control next to it allows it, because no pattern is left in the text.
2. Open **Press release text after the approved publish step** and **Test card number from a unit-test fixture**. Content scanning blocks both; lineage allows both and says why.
3. Open **Roadmap pasted by someone who gave notice last week**. The policy says warn; the insider-risk signal raises it to block.
4. Switch **Rollout mode** to *Monitor first*: decisions are logged as "would block" and nothing is enforced, the way a pilot usually starts.
5. Open **Scorecard**: precision, recall and exact-decision rate for both controls against the seeded ground truth, with the pilot success criteria worked out from those numbers.
6. Open **Try your own**: build an event from a source, the steps it went through, a destination and some text. Choose the device group `byod-unmanaged` to see the pilot scope guard refuse to evaluate it.

The "what to tell the buyer" paragraph is written by a model through a shared free gateway. The page says which model wrote it and whether it was a small fallback model. If the model is busy, offline, or words the answer against the decision, the page shows a plain template instead and says so.

## Why it is built this way

- **Code decides, the model phrases.** Labels, lineage, policy and scores are plain tested code. The model only explains, and its text is rejected if it states a different decision.
- **One miss is left in on purpose.** Data retyped from a photographed screen has no trail, so nothing sees it. The scorecard shows 12 of 13 and says why.
- **The comparison control is illustrative.** It is a simple content-only control written for this demo, not a real product.
- **Scope is explicit.** Events from device groups outside the pilot are not evaluated and not scored.

## Run it

```bash
pip install -e ".[dev]"
pytest -q
uvicorn exfil_lineage.api:app --port 8080     # open http://localhost:8080
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai uvicorn exfil_lineage.api:app
docker build -t exfil-lineage . && docker run -p 8080:8080 exfil-lineage
```

## Technical details

- Python 3.11, FastAPI, a single static page. No database: the 18 cases, 10 sources and 7 destinations are in `src/exfil_lineage/data.py`.
- `classify.py`: pattern tagger (secrets, card numbers with a Luhn check, email lists, financial and HR markers, code density). Used to tag sources at rest and, in the content-only control, to read pasted text.
- `lineage.py`: labels start at the source and travel along each step (copy, export, summarize, rename, encode, paste). Only an approved `publish` clears everything and an approved `redact` clears personal data and secrets. A source registered as synthetic yields no labels. A case with no source gets none and says so.
- `policy.py`: highest label level by destination class gives allow, warn or block. Outbound classes (consumer AI, AI extension, external MCP tool call) block high and critical data and warn on medium. A company-approved AI tenant allows everything but secrets, which warn. An elevated insider-risk signal turns warn into block.
- `scoring.py`: both controls run over the same cases. Precision and recall treat warn and block as an intervention; exact-decision also checks which one. Out-of-scope events are listed, not scored. Scores are pinned in tests.
- `narrate.py`: calls `POST /v1/chat/completions` on the shared gateway with a 110-token cap and a visitor id, retries once when the gateway reports busy, and labels the tier from `x_tier` and `x_label`. `valid()` requires the decision word and rejects any other.
- Endpoints: `GET /health`, `GET /api/cases`, `GET /api/cases/{id}`, `POST /api/evaluate` (`case_id` or `custom`, `mode` enforce or monitor), `POST /api/narrate`, `GET /api/score`, `GET /api/policy`, `GET /api/options`.
- Container: non-root, `$PORT`, read-only filesystem compatible, 256 MB. `LLM_GATEWAY_URL` is the only setting.
- Tests: `tests/` covers the classifier, policy matrix, propagation and clearing rules, scope guard, monitor mode, the pinned scorecard, request validation, and the narration checks with a stubbed gateway.

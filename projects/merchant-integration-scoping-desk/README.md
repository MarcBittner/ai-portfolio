# merchant-integration-scoping-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![a merchant email read into a profile, a webhook replay with blocking findings, and an integration plan with days](docs/screenshot.png)

The first hour of a merchant integration, done before the sales call is over. A merchant emails about accepting HSA/FSA funds at checkout. The desk reads the email, replays the merchant's payment webhooks against an order state machine, and produces an integration plan with working days, the problems found, and the questions still to ask.

**Live:** https://merchant-integration-scoping-desk.demo.tanglement.ai. All merchants, orders and logs are invented.

## Try it in three minutes

1. Press **1. Supplement store, standard checkout**, then **Scope this merchant**. Rules read the platform, gateway and capture timing straight from the email, each shown with the words it relied on. The replay is clean and the plan is 3.5 working days.
2. Press **2. Subscription brand, split payment**. The log has a duplicate delivery, a refund that arrives before its capture, a capture with no authorization, and a split payment whose parts do not add up to the order total. Each finding names the order and what happened, blocking ones first, and the plan grows a fix step for each.
3. Press **3. Headless storefront, charge on shipment**. The merchant never says "custom" or "capture on ship". With the model box ticked, a model reads the email and proposes both, with a quote. A quote that is not in the email is thrown away. The replay shows the capture came 216 hours after authorization, past the window, and the plan adds re-authorization. Untick the box and run again: the fields stay unknown and the plan says what to ask the merchant instead of guessing.
4. Press **Write the call brief** for three sentences you could say on the call. If the model states a number that is not in the computed facts, the template text is shown instead.
5. **Show evaluation** lists what the rules alone get right, where they abstain, and how the replay checker scores against labelled logs.

The page always says which tier answered (the free hosted models, the small fallback model, or no model).

## Why it is built this way

- Webhooks arrive twice, late and out of order. The replay treats arrival order as untrustworthy, counts each event id once, and checks capture, refund and split totals in cents.
- Authorization windows differ by gateway, so the check takes the gateway from the email. The windows in the table are illustrative defaults, not any provider's current terms.
- The model only fills fields the rules left unknown, and only with a quote found in the email. It never writes a finding, a day count or a decision.
- When a field is still unknown the plan refuses to give a calendar date and lists the question. A confident wrong platform would cost more than a question.
- The page works with no model at all. The tests and the evaluation never call one.

## Run it

```bash
cd projects/merchant-integration-scoping-desk
pip install -e ".[dev]"
ruff check src tests && pytest -q
PORT=8080 uvicorn mis.api:app --app-dir src   # set LLM_GATEWAY_URL to enable the model path
```

## Technical details

- Python 3.11, FastAPI, one static page. `GET /health` for the host; 256 MB container; no database, no state.
- `profile.py`: regex rules for platform (Shopify, BigCommerce, custom), gateway (six known), capture timing, subscriptions and split payment. `merge_model` accepts a model value for an unknown field only when the value is in the allowed set and its quote is a substring of the email.
- `events.py`: replay in delivery order. Eight finding codes: duplicate delivery, out of order (per order), capture without authorization, refund before capture, over capture, over refund, authorization expired (per-gateway window), split-tender total mismatch.
- `scope.py`: platform step table plus steps added for subscriptions, split payment, capture on ship and each distinct finding; calendar days assume 80 percent focus. Totals use `math.fsum`.
- `llm.py`: stdlib client for the shared gateway (`LLM_GATEWAY_URL`), one extraction call and one brief call, both labelled with the gateway's tier. Brief output is accepted only if every number is in the facts.
- `evaluate.py`: 12 labelled emails (platform and capture: right, abstained, wrong) and 8 labelled replay logs (true, false and missed findings). Rules only.
- API: `POST /api/analyze`, `POST /api/brief`, `GET /api/samples`, `GET /api/eval`.

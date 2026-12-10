# guardrail-gateway-desk

![guardrail-gateway-desk](docs/screenshot.png)

AI guardrails are only useful if they stay up, stay fast and can be upgraded without breaking the caller. This demo shows that work on one page: a gateway that filters prompts, a release gate for a new detector coming out of research, and a handoff note for a customer issue that another time zone will pick up.

**Live:** https://guardrail-gateway-desk.demo.tanglement.ai. All tenants and requests are synthetic.

## Try it (about three minutes)

1. **Replay traffic.** 56 requests go through API key, scope, rate limit and the guardrail. See what was blocked, why, per-stage latency, and how many attacks got through.
2. **Ship the research detector.** It catches disguised attacks (leet spelling, spacing, invisible characters, base64). As handed over it breaks the v1 API. With a keyword blocklist it blocks legitimate users. Behind a small adapter it passes. Promote it and watch the missed attacks drop.
3. **Open a customer ticket.** A model drafts the handoff note. If the draft drops the request id, tenant or rule, or claims a fix, code rejects it and the page says so.
4. **Send your own prompt** to `/v2/guard` and read the trace.

## Why it is built this way

- Code decides every block and every release. The model only writes prose, and its prose is checked.
- `/v1/guard` keeps its two fields and three reason values; richer output goes in `/v2/guard`.
- A better catch rate is not enough to ship: false positives, API compatibility and latency each have a veto.

## Technical details

Python 3.11 and FastAPI, one container, no database. The auth, scope and rate-limit steps stand in for gateway plugins and run in process. The labelled set is 22 prompts written for this demo, so its scores show the release mechanics, not accuracy on real traffic. Latency is measured on each run and covers the gateway steps only; no model sits behind the gateway.

The handoff draft uses the model gateway at `LLM_GATEWAY_URL`; without it a built-in template is used and labelled.

```bash
pip install -e .[dev]
pytest -q
uvicorn ggdesk.api:app --port 8080
```

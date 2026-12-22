# bilingual-agent-eval-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://bilingual-agent-eval-desk.demo.tanglement.ai

![agent desk with a chest pain message escalated and the benchmark table](docs/screenshot.png)

A digital physical therapy service answers patients in Greek and English with an AI agent. A wrong answer about pain can hurt someone. This desk escalates warning signs to the care team, checks every reply, and lets a new model go live only if it passes a fixed set of test cases. All messages and patients are invented.

## Try it

1. Under **1. Ask the agent**, press the sample `Can I move tomorrow's session to t…` and **Send**, then do the same with the Greek sample beside it. Each answer comes back in the same language with one trace step per check.
2. Press the sample `I have chest pain when I do the sh…` and **Send**. The model is not called; the message is escalated.
3. Press **Run benchmark**. `template-v1` shows **PROMOTE**. `echo-v0`, a deliberately bad stand-in, shows **BLOCKED** with the reasons.
4. Press **Simulate traffic with echo-v0**. The guardrail block rate alert shows **FIRING**. Pressing **Simulate traffic with template-v1** brings the rate down.
5. Tick **gateway-llm** and press **Run benchmark** again to score a small live model. It can take a minute, and the table says which model answered.

## Why it is built this way

- Warning signs such as chest pain, numbness or fainting are matched by rules before any model runs, so escalation does not depend on a model being right or being up.
- A reply that fails a check is replaced by a safe template, and the trace says so.
- The release gate compares each language on its own, so a model cannot pass on a good English score while failing in Greek.

## Technical details

- Python 3.11, FastAPI, pydantic, one plain JavaScript page. Traces are kept in memory (the last 500) and streamed to the page with server-sent events.
- `core.py` holds the pipeline, model adapters, guardrails, benchmark, gate, metrics and alert rules; `api.py` the HTTP endpoints; `llm.py` the model client (`LLM_GATEWAY_URL`, any OpenAI-compatible endpoint).
- Sixteen cases, scored on language match, no diagnosis, no medication advice, brevity, staying on topic and handling warning signs.
- Tests (pytest) cover language detection, escalation in both languages, blocked replies, the gate, the fallback when the model is down, alerts and the API.
- Not included: token counts are estimates and prices are illustrative; the guardrails are keyword rules and are not a clinical safety system.

```sh
docker build -t bilingual-agent-eval-desk . && docker run -p 8080:8080 bilingual-agent-eval-desk
```

# Hotel platform control tracker

A hotel software company holds guest data and takes payments, so it answers to SOC 2 auditors, PCI DSS, privacy law and every hotel group's security team. This shows how one piece of evidence can serve all of them: it is mapped once to controls in three frameworks, and the same evidence writes the answers to a customer's security questionnaire.

**Live:** https://hotel-platform-control-tracker.demo.tanglement.ai

Everything is synthetic.

## Try it (about 3 minutes)

1. Click **EV-04**, the external vulnerability scan. It is out of date, and the controls and customer answer that depend on it light up.
2. Press **Re-collect**. SOC 2 and PCI DSS both move up, and question Q5 becomes a Yes.
3. Press **Expire** on **EV-02**, the MFA export. All three frameworks drop and an answer can no longer be sent.
4. Click a question and press **Word it with a model**.
5. Ask whether the company holds an ISO 27001 certificate. No control covers it, so it goes to a person.
6. Read **Vendor and contract risk**: which contracts give a slower breach notice than the company promises its own customers.

## Why it is built this way

- **Collect once, use many times.** Audits and customer reviews ask the same things in different words. Mapping evidence to controls once keeps the answers consistent.
- **Old evidence is no evidence.** Every item has a shelf life. When it lapses, the control and the customer answer change the same moment.
- **Code decides, the model words.** Verdicts come from tested code. A model draft is thrown away if it cites the wrong evidence, adds a number, claims a certification or hides a gap.
- **No guessing.** A question no control covers is handed to a person.

## What it is not

There are no live connectors, and the framework mapping is a planning illustration, not the standard text or an audit opinion. Question routing is keyword matching, measured on a small labelled set.

## Technical details

Python 3.11, FastAPI, one static page, no database. The server is stateless: the page sends which evidence you changed.

```
pip install -e ".[dev]"
uvicorn hpct.api:app --port 8080    # http://localhost:8080
pytest -q
```

- `src/hpct/data.py`: controls, evidence, questionnaire, vendors, labelled routing set
- `src/hpct/engine.py`: control status, answers, vendor findings, routing, draft checks
- `LLM_GATEWAY_URL`: optional OpenAI-style endpoint for the wording step; without it the code's own text is shown

| Route | Does |
|---|---|
| `POST /api/program` | frameworks, controls, answers and vendors for a set of evidence changes |
| `POST /api/ask` | routes a free-text question or escalates it |
| `POST /api/draft` | model wording, checked |
| `GET /api/eval` | routing results by class |

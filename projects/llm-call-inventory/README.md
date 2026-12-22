# llm-call-inventory

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://llm-call-inventory-demo.tanglement.dev

![inventory of model calls with one call opened](docs/screenshot.png)

A health research company often cannot say in one place which of its services call an AI model, which model, and whether patient data goes with it. This demo reads the code of five sample services, lists every model call, and says what is wrong with each. The services, contract terms and patient text are invented.

## Try it

1. Press **Scan services**. You see **5 model calls found, 4 need work**.
2. Click the **visit_summary.py** row. It lists a moving model alias, a model that is not approved and a way around the gateway, above the line of code.
3. Press **Send through gateway**. It says **Refused. Nothing is sent.**
4. Under **Add a model**, press **Add to approved list**. It is refused because `gpt-4o` is not a pinned version. Change **Model** to `gpt-4o-2024-08-06` and press it again: **Added**.
5. In the gateway box, change **Model** to `gpt-4o-2024-08-06` and press **Send through gateway**. It says **Allowed. 3 identifiers removed** and shows the text that would be sent.

## Why it is built this way

- The code is parsed, not run and not searched as text. A scan can cover any service without its secrets or dependencies.
- The inventory and the gateway use one rule function, so the report cannot approve a call that the gateway would refuse.
- A model picked at run time is refused. A list cannot approve a model nobody can name.
- Each gateway record carries the hash of the one before it, so an edited record shows up in an audit.

## Technical details

- Python 3.11 and FastAPI, with the standard `ast` module for scanning. One HTML page with plain JavaScript.
- The scanner reads Anthropic, OpenAI-compatible and AWS Bedrock call shapes. It works out the model from literals, module constants and environment defaults.
- The data class is a guess from parameter and variable names, and the screen shows which names led to it. A person has to confirm it.
- The list and the log are held in memory, shared by visitors, and reset on restart.
- Not included: a real provider call, sign-in, scanning a whole repository, languages other than Python. Redaction covers a few identifier patterns and is not full de-identification.
- Tests (pytest) cover the scan results, the approval rules, refusal and redaction, and the log chain.

```sh
pip install -e ".[dev]" && uvicorn call_inventory.app:app --port 8080
```

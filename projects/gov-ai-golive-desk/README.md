# gov-ai-golive-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://gov-ai-golive-desk-demo.tanglement.dev

![release test failing because an old circular was retrieved](docs/screenshot.png)

A team that builds AI tools with government departments has to answer four questions for every tool: what to build, whether its answers are safe to release, whether the department can run it, and which engineer is covering it from where. This desk works through three examples: pension questions, pest advice to farm officers, and clinic stock. Every country, person and document is invented.

## Try it

1. Open **Release test** and press **Run release test**. It fails: the pension question was answered from a 2019 circular that has been replaced.
2. Tick **Use current documents only** and press **Run release test** again. It passes.
3. Open **Go-live and handover**. Tick **Monitoring on** and **Officer signs every decision**, and set **Government engineers trained** to 2. The decision changes to **Ready to go live**. Press **Record decision**.
4. Open **Problem and design** and set **Data** to **May use a hosted service**. The model hosting choice and its reason change.
5. Open **Engineers across countries** and change the lead for clinic stock to **Lindi, Ombwe**. The overbooking and distance warnings go, and a coaching note appears.

## Why it is built this way

- The release test runs each question through the same code a user hits, so a passing report is about the real tool.
- Questions the tool must refuse count as much as questions it must answer. A confident wrong answer can send a person home without a pension.
- The design comes from four plain facts about the department, with a reason beside each choice, so an official can challenge it.
- Go-live needs a named owner, a runbook and two trained government engineers, not only a passing test.

## Technical details

- Python 3.11, FastAPI, Pydantic models for the design and test report, one static HTML page. API docs at `/docs`.
- Retrieval is BM25 over a few short passages. Superseded passages can be excluded, and a minimum score decides refusal.
- By default the answer is the retrieved passage itself and no language model is called. With `LLM_GATEWAY_URL` set to an OpenAI-compatible endpoint, a model writes the sentence, and it is used only if its words and numbers are supported by the passage.
- Tests: pytest over the release test, go-live rules, design changes, team warnings and the model check, run in CI.
- Not included: sign-in, a database, vector search, real government data. Data is held in memory, is shared by all visitors and resets on restart.

```sh
docker build -t gov-ai-golive-desk . && docker run -p 8080:8080 gov-ai-golive-desk
```

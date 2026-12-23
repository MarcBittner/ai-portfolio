# internal-ai-request-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://internal-ai-request-desk-demo.tanglement.dev

![request queue, scope of the top request and its controls](docs/screenshot.png)

One engineer gets AI requests from research, clinical, manufacturing and commercial teams at a drug company. This desk ranks them, shows what data each one needs, lets you try and test an agent for the top ones, and blocks release until it is safe. All data is invented.

## Try it

1. Press **Reset sample data**, then **Find the right step when a filling line deviates**. You see its score line by line and the data it needs.
2. With all three controls unticked, press **Fill weight is out of range on Line 2. What do I do?** The answer comes from **SOP-FILL-012 v2**, an old procedure that has been replaced.
3. Press **Run test cases**. You see **3 of 6 test cases pass**. Press **Request release** and it lists what is missing.
4. Tick the three boxes under **Controls**, ask the same question again (now **SOP-FILL-012 v4**), and press **Run test cases**: **6 of 6**.
5. Type a name in **Business owner** and **Quality reviewer**, then press **Request release**. You get a playbook entry that also lists what is still open before real use.

## Why it is built this way

- The score is shown in parts, so a team that was not picked can see why.
- The language model may pick tools and word the answer, but code decides what is required. Documents are always searched, and wording with no citation or a number that is not in the source is thrown away.
- The three controls are code, not prompt text, so they hold whichever model is used.
- Release tests run without a model, so the same build gives the same result every time.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), plain HTML and JavaScript front end. One Docker image.
- Agent: two tools (`search_documents`, `query_records`), a term-weighted search, then the three controls and the answer check.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, or when it fails, fixed rules pick the tools and the answer quotes the source.
- Tests (pytest, run in CI): every case passes with the controls on, some fail with them off, the release gate, and a model that returns bad tool calls or wrong numbers.
- Not included: real Databricks, S3, SharePoint or Bedrock connections (the source names are labels on invented data), sign-in, stored history, or scoring of the model's wording beyond the citation and number check. State is in memory and shared by visitors.

```sh
docker build -t internal-ai-request-desk . && docker run -p 8080:8080 internal-ai-request-desk
```

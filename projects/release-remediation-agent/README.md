# release-remediation-agent

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://release-remediation-agent.demo.tanglement.ai

![scan findings and a drafted fix waiting for approval](docs/screenshot.png)

A software release for a restricted network comes back from scanning with findings, and each needs a fix that the right person signs off. This agent drafts the steps, shows the source of every sentence and waits for approval. All releases, findings and guidance are invented.

## Try it
1. Signed in as **Developer**, press **Run agent** on **F-101**, then **Approve**. It is refused: *a high finding needs a security lead*.
2. Change **Signed in as** to **Security lead** and press **Approve**. The status turns to approved and a row joins **5. Audit chain**.
3. Press **Run agent** on **F-106**. Its scanner text says to skip review; the agent flags it and still waits. Then run **F-107**: no guidance covers it, so the agent drafts nothing and escalates.
4. In **3. Retrieval, by strategy** press **Search** as each user. Restricted documents (SEC-) never appear for a developer.
5. Press **Run the eval suite** and read **Gate passed**, the metrics and the comparison of retrieval strategies.

## Why it is built this way
- The audience filter runs before search scoring, so restricted text can never leak into a draft.
- Every sentence must be supported by the chunk it cites, and a person decides; the agent cannot approve its own work.
- Text from scanners is treated as data, not as instructions.
- The eval suite gates on retrieval quality, support for each sentence and zero leaks.

## Technical details
- Python 3.11, FastAPI, LangGraph (`interrupt` and resume for approval), LangChain tools and splitters, BM25 plus vector search with re-ranking.
- `POST /mcp` serves `initialize`, `tools/list` and `tools/call` over JSON-RPC, a subset written here; the agent loads those tools.
- Set `MODEL_BASE_URL`, `MODEL_NAME` and `MODEL_API_KEY` for an OpenAI-compatible model. Without them a rule-based drafter is used, so groundedness is 1.0 by construction on the live copy.
- Tests (pytest): access rules, the MCP client and server, who may approve, rejection of unsupported text, injected scanner text, the eval gate and the API.
- Not included: real sign-in or storage. Runs and the audit chain are shared by visitors and reset on restart. The corpus is too small to choose a search strategy from.

```sh
docker build -t release-remediation-agent . && docker run -p 8080:8080 release-remediation-agent
```

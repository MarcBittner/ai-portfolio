# doc-routing-release-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://doc-routing-release-gate-demo.tanglement.dev

![approach comparison and release check](docs/screenshot.png)

A company wants its incoming invoices, orders, contracts, claims and support requests filed automatically. The team building it has to answer two questions: which approach to ship, and whether the next change will make things worse. This app measures both on 200 test documents, some of them poor scans. All data is invented.

## Try it

1. Read the table under **1. Choose the approach from the client's limits**. Only the small network is marked **yes**.
2. Set **Filed right, at least (%)** to 75 and press **Recommend approach**. All three approaches now meet the limits, and the note for the client says which to ship.
3. Under **2. Test a change before it ships**, choose the rules edit in **Proposed change** and press **Run release check**. It says **BLOCKED** and lists the document types that get worse. Open **See documents it breaks**.
4. Choose **Switch to example lookup** and check again. It is better overall but still blocked, because invoices get worse. Then choose **Switch to the small custom network**: it passes.
5. Under **3. Route one document**, choose the sample **Document that gives the system orders** and press **Route document**. Every approach sends it to a person.

## Why it is built this way

- A change is judged per document type, not on the average, so a gain on contracts cannot hide a loss on invoices.
- Test documents use wording the approaches were not built from, so a high score is not memory.
- Personal data is masked before any classifier sees the text, and text that gives orders goes to a person whatever the classifier thinks.
- The network is trained in PyTorch and served as plain weights with numpy, so the running service stays small.

## Technical details

- Python 3.11 and FastAPI (API docs at `/docs`); TypeScript front end with no framework.
- Three approaches: keyword rules, BM25 lookup of labelled examples, and a two-layer network over hashed words and character trigrams (`src/docgate/train.py`).
- An MCP server (`python -m docgate.mcp_server`) offers `route_document`, `compare_approaches` and `check_release` to a coding agent.
- A hosted-model router (`methods.hosted`) asks for structured output through a tool call and treats anything off-schema as "send to a person". Its request and reply handling are tested against a fake transport. It is not part of the comparison, and the site makes no model API calls.
- Speed is measured on the server running the app. Compute cost assumes $0.04 per CPU hour.
- Tests: pytest for the split, the gate, masking, injection probes, the API and MCP tool list; a Node test for the display formatting.
- Not included: OCR of image files, sign-in, storage, production monitoring.

```sh
docker build -t doc-routing-release-gate . && docker run -p 8080:8080 doc-routing-release-gate
```

# video-story-architecture-review

![advice tab](docs/screenshot.png)

A working architecture review of an invented AI video startup. It reads a bundle of messy documents (roadmap, vendor price sheets, privacy notes, an outside agency's proposal, a scanned change order, a network spec, a test sheet and a founder email) and produces what a technical advisor would hand a non-technical founder:

- a **build-versus-buy cost model** per component, with the volume at which building overtakes buying;
- a **youth-data privacy screen** against COPPA and FERPA, with the exact gaps and what to ask;
- an **agency proposal scorecard** with the negotiation asks it implies;
- a **camera network check** that does the bandwidth arithmetic.

Every number links to the page and character span it came from. When the documents do not say something, the system says "not found" and puts the question in a review queue instead of guessing.

Live: https://video-story-architecture-review.demo.tanglement.ai

## Try this (about three minutes)

1. **Extract the facts.** Each value has a document and page; click a row to see the highlighted span. The agency price says NOT FOUND because the latest change order is smudged; the system will not quietly use the older price.
2. **See the advice.** Rendering and recognition are cheaper to buy at this volume; recognition is flagged because the vendor's claimed accuracy is above what the pilot clips showed. Change the pilot count or volume and the break-even moves.
3. **Ask what the documents never say.** The proposal has no Definition of Done: the answer is "not found" and the question is queued.
4. **Run the eval gate.** Recall and false positives per document type; press "Break it" and the gate blocks the change.

In the Review queue a correction must cite a page, is written to a hash-chained audit log, and changes the advice (correct the agency price and the scorecard moves). The Ask and Advisor memo tabs can use the shared free language model; the page says which tier answered.

## Why it is built this way

An advisor's value is judgement under missing information. So the code decides (prices, break-evens, scores, bandwidth) from cited facts, the model only checks answers and phrases a summary, and anything the documents do not support goes to a human. The data is synthetic and shaped like a real review: a scan with a smudged figure, an amendment that changes an earlier number, a decoy email with a different price.

## Technical details

- **Stack:** Python 3.11, FastAPI, SQLite (in memory), a single-page UI. No external services except the LLM gateway.
- **Pipeline:** scan repair (rotation detection and digit/letter fixes) -> redaction of a child's date of birth and a parent's contact details before indexing -> structure-aware chunks -> hybrid retrieval (BM25 plus hashed embeddings, rank-fused) -> per-term pattern read -> citation check (quote must match the page at the stated offsets) -> abstain or route.
- **Amendment chain:** the latest readable value wins and lists what it supersedes; if the latest document changes a term but its value cannot be read, the term goes to review rather than falling back to a stale value.
- **Advice (`advisor.py`):** pure functions of the verified claims. A missing input yields "input missing", never an assumed value. Custom builds are amortised over 24 months. The privacy screen is a screening aid against public COPPA/FERPA requirements, not legal advice.
- **Model use:** answers are accepted only if the quoted passage exists verbatim in the retrieved text, any number in the answer appears in the quote, and a superseded document is not cited; the memo summary is rejected if it contains a number not in the facts. Gateway failures and the answering tier are shown in the UI.
- **Eval:** labelled answer key (`corpus.KEY`), per-document-type recall and false-positive rate, baseline in `eval/baseline.json`, reproduced exactly offline: `./run.sh eval` (variants `no_ocr_repair`, `no_unreadable_check` must fail the gate).
- **Run:** `./run.sh setup && ./run.sh serve`; tests `./run.sh test`; container listens on `$PORT`, `GET /health`, 256 MB. `LLM_GATEWAY_URL` selects the gateway; unset means offline.
- **Browser walk:** `python scripts/walk.py http://localhost:8010 out/` drives the four guided steps.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).

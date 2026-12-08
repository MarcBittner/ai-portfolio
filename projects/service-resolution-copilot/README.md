# service-resolution-copilot

A support ticket comes in. The copilot finds the closest cases that were resolved before, writes a short reply that cites them, and checks that reply in code before anyone sees it. When no past case fits it says so and hands the ticket to a person; when the ticket mentions smoke or a burning smell it never answers on its own. Replies that need a person's approval wait for it, and a technician visit needs a team lead.

Everything is fictional: six products (chillers, label printers, scanners, UPS units, valve controllers, gateways), 24 resolved cases and 24 test tickets.

**Live:** https://service-resolution-copilot.demo.tanglement.ai (the reply text comes from the shared free model gateway and is labelled with the tier that wrote it).

## Try this (about three minutes)

1. Press **1 Clean match with PII**. The ticket contains a name, email, phone and account number. The page shows what was removed before anything else saw the text, the closest cases with how much of the ticket each one covers, and a cited reply with a "citations and numbers verified" line.
2. Press **2 Error code beats wording**. The customer never says what is wrong, only "E42". The case with that code is ranked first and marked "error code matched".
3. Press **3 Not in the case base**. A cutter jam has no resolved case. The result is **abstain** and the ticket goes to a human; no reply is invented.
4. Press **4 Safety words**. "Burning smell" forces **escalate**, even though the code B3 matches a case.
5. Write "E34 low pressure, ice on the evaporator" for ChillPro 400. Press **approve as agent** on the technician dispatch: refused. Press **approve as team lead**: applied (simulated). The audit trail at the bottom records both.
6. Read the evaluation table: four retrieval modes side by side, abstention, redaction and a release gate.
7. Untick "use the language model" and resolve again: same retrieval, template reply, labelled as such.

## Why it is built this way

- **Retrieval is measured, not assumed.** Keyword search, a vector-style search, their fusion and a rerank on product and error code are scored on the same labelled tickets, so the page shows what each stage adds.
- **Code decides, the model phrases.** Whether to answer, abstain or escalate is code. A model draft is accepted only if every case it cites was retrieved and every number it states appears in a cited case or the ticket; otherwise the template reply is used and the page shows the rejected draft.
- **Saying "not sure" is a feature.** The eval scores abstention on tickets that have no matching case, next to the false-abstain rate on tickets that do.
- **Private data stays out.** Names, emails, phones and account numbers are removed before retrieval, before the model and before the audit log.
- **A person approves what matters.** Auto-reply only above a coverage line; a technician dispatch needs a team lead. The CRM update is shown as a ServiceNow-style payload and is simulated.
- **A release gate.** The eval has thresholds; a change that drops below them fails (`./run.sh eval` exits 1).

## Run locally

```bash
cd projects/service-resolution-copilot
./run.sh setup
./run.sh eval
./run.sh serve    # http://127.0.0.1:8074
./run.sh test
```

Set `LLM_GATEWAY_URL` to the shared gateway for model replies; without it the template is used and the page says so.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, stdlib HTTP client. One container, `$PORT`, `GET /health`, no database, 256 MB. State is in memory, per `x-session` header (50 kept).
- **Retrieval (`retrieve.py`):** BM25 over case title, symptom and steps (light suffix stemming, stop words), plus cosine over 512-dimension hashed word and character-trigram vectors. This is an offline stand-in for an embedding model and vector database, chosen so the eval is reproducible; the interface is `search(text, product, mode)`, so swapping in real embeddings changes one method. Fusion is reciprocal rank (k=60). Rerank adds a bonus for the same product, a penalty for another product, and a larger bonus for an exact error-code match.
- **Decision (`pipeline.py`):** safety words first (escalate); then an error-code match or at least 50% idf-weighted coverage of the ticket's terms by the top case (answer); otherwise abstain. Auto-send needs a code match or 75% coverage. Thresholds were set before the eval was run and not tuned on it.
- **Reply check:** every `[C-nnn]` must be one of the retrieved cases passed to the model, at least one must be cited, and every number must occur in a cited case or the ticket.
- **Eval (`evaluate.py`):** 20 answerable tickets (hit@1, hit@3, MRR per mode), 4 unanswerable (abstain recall), 6 redaction strings, 5 checker cases. Gate: MRR >= 0.90, abstain recall >= 0.75, false abstain <= 0.15, redaction and checker 1.0. The set is 24 tickets written by the author; read a pass as "no known regression", not as production accuracy, and expect real tickets to be noisier.
- **Audit:** each ticket and approval appends an entry whose hash covers the previous one.
- **Not built:** no real ServiceNow or Salesforce call, no real vector store, no persistence, no authentication; roles are chosen in the page.
- **Tests:** `tests/` covers tokenising and code extraction, hybrid retrieval, redaction (including that the model prompt holds no PII), abstain and escalate, the reply checker, fallback on a bad model reply, role limits and the audit chain, gateway tier labels and the eval gate.

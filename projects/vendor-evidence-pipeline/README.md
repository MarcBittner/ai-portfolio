# vendor-evidence-pipeline

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://vendor-evidence-pipeline.demo.tanglement.ai

![vendor evidence pipeline screen](docs/screenshot.png)

A company that buys software has to check each supplier's security. The proof arrives as reports, scanned letters, spreadsheets and web pages. This demo reads all of them, answers six security questions with the exact sentence that supports each answer, and shows what happens when a file is broken, an AI provider is busy or the money runs out. The supplier and its documents are invented.

## Try it

1. Tick **Queue delivers one message twice**, then press **Run pipeline**. Each file shows which reader handled it. The repeat is marked **skipped duplicate**, and the damaged continuity plan lands in the dead-letter queue after 3 attempts.
2. Set **Providers** to **Bedrock throttled** and press **Run assessment**. OpenAI answers instead. **Restore test** reads **No evidence**, because its file never got in.
3. Press **Replace with the corrected file and redrive**, then **Run assessment** again. **Restore test** turns **Met**, and repeated questions come from the cache at no cost.
4. Under **Gate a pipeline change**, keep **Skip OCR to save cost** and press **Run evaluation**. It is blocked, because the scanned pentest letter can no longer be read.
5. Press **Reset**, **Run pipeline**, set **Providers** to **All healthy** and **Budget** to **$0.001 (tight)**, then **Run assessment**. The questions the budget cannot cover read **Not run**.

**Ask a real model** on any finding sends the same evidence to a free hosted model. The reply is shown only if it has the required shape and quotes words that are really in the evidence.

## Why it is built this way

- The worker takes an SQS-shaped batch and reports failed messages one by one, so one bad file never makes the good ones run again.
- Work is keyed on a hash of the file, so a message delivered twice adds nothing.
- The budget is checked before a model is called, using the dearest provider a fallback could reach, so a fallback cannot overspend.
- A change to parsing or chunking ships only if it answers the expected set as well as the current pipeline.

## Technical details

- Python, FastAPI. PDF text with pypdf, scanned pages with Tesseract, spreadsheets with openpyxl, web pages with the standard library parser.
- LiteLLM Router with fallbacks across three deployments named for Amazon Bedrock, OpenAI and Google Vertex AI. They are stand-ins inside the app: no cloud account is called. Token counts and list prices come from LiteLLM.
- Where the stand-ins reply, the finding itself is read by rules in the code. Only **Ask a real model** calls a model, at the address in `LLM_GATEWAY_URL`.
- The queue and the vector index are in memory. Embeddings are hashed word counts, not a model.
- Each step is an OpenTelemetry span, shown in the trace table.
- [infra/queue.tf](infra/queue.tf) declares the queue, dead-letter queue, Lambda mapping and alarm in Terraform. It passes `terraform validate` and has not been applied.
- Tests cover retry and dead-letter handling, redrive, duplicates, fallback, cache, budget, quote checking, uploads and the evaluation gate. CI runs them and builds the image.
- Not included: sign-in, stored data, Amazon Textract, a real embedding model. Each browser tab gets its own copy of the data, kept until the server restarts.

```sh
docker build -t vendor-evidence-pipeline . && docker run -p 8080:8080 vendor-evidence-pipeline
```

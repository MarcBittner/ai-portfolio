# policy-corpus-ingest-api

A small data platform for Chinese-language policy notices, end to end: collect from three differently shaped sources, parse into one record, drop duplicates, enrich each notice in English with a model whose output is checked by code, search in English and Chinese, and answer questions with citations. The AWS layout for running it is a Terraform file you can read in the page.

**Live:** https://policy-corpus-ingest-api.demo.tanglement.ai · every notice is synthetic and invented for the demo; nothing is crawled.

## Try this (about three minutes)

1. **Collect.** Press "Ingest all three". A gazette HTML page, a plain-text notice board and an RSS feed are parsed into the same record. The same notice appears in two of them; the second copy is reported as a duplicate and skipped.
2. **Enrich.** Press "Enrich all notices". Code pulls out the issuing body, document number, amounts and dates. A model writes an English summary and a topic. Four checks follow: length, every number in the summary must appear in the notice, the topic must be in the allowed list, and it must agree with a keyword rule. A failed check means the rules' answer is stored and the page says so. The page also shows which model answered; on the small shared model it often fails a check, which is the point.
3. **Search.** Press "semiconductor subsidy", then "稀土", then "data export". English queries are expanded through a small glossary into Chinese terms (shown above the results), and Chinese queries match the original text.
4. **Ask.** Press "EV export rules?". The answer must cite the retrieved notices by number. An answer that cites a notice that was not retrieved is rejected and an extractive answer is shown instead.
5. **AWS layout.** Press "Show main.tf" for the S3, SQS (with dead-letter queue), RDS Postgres and ECS layout this pipeline maps to. It is a reference and is not applied here.

## Why it is built this way

- One record shape from three layouts. Each source gets a small parser; everything after parsing is source-agnostic, so a fourth source is one parser.
- Duplicates are found by a hash of the normalised title and body, so a notice reposted with different spacing or width is still one record.
- The model never supplies facts that code can extract. Issuer, number, amounts and dates come from rules; the model only writes the summary and chooses a topic.
- Chinese search needs no word segmenter: each character is indexed as a token and a query is a phrase, so two-character words work.
- Honest labels throughout: every model call shows its tier and model, and every stored field says whether the model or the rules produced it.

## Run it locally

```bash
cd projects/policy-corpus-ingest-api
pip install -e ".[dev]"
PYTHONPATH=src DJANGO_SETTINGS_MODULE=policyflow.settings gunicorn policyflow.wsgi --bind 127.0.0.1:8080
pytest -q && ruff check src tests
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to use a model; without it enrichment and answers use the rules and the extractive fallback and say so.

## Technical details

- Django 5 (one app, no templates or auth), SQLite in `/tmp` (rebuilt on start, reset on page load), gunicorn with one worker and four threads. A production build would use Postgres; the model and queries are plain ORM plus one FTS5 table.
- Endpoints: `POST /api/ingest`, `POST /api/enrich/<id>`, `GET /api/docs`, `GET /api/search?q=&topic=`, `POST /api/ask`, `GET /api/infra`, `GET /health`.
- Enrichment calls use `max_tokens=60` so the shared gateway routes them to its small CPU lane.
- `infra/main.tf`: S3 raw bucket with versioning and an object-created notification, SQS parse queue with redrive to a DLQ, RDS Postgres 16 (encrypted, 7-day backups, managed password), ECS cluster.
- Tests (`tests/`): parsers per layout, cross-source dedupe, hash normalisation, rule enrichment, rejection of an invented number, rejection of a disagreeing topic, bilingual search with glossary and topic filter, citation checking, API surface.

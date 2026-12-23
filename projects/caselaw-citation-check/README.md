# caselaw-citation-check

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://caselaw-citation-check-demo.tanglement.dev

![a drafted legal answer with each sentence marked supported or flagged](docs/screenshot.png)

A lawyer can use a drafted answer only if every sentence is backed by the law it cites. A model can cite a case that does not exist, a section that has since been replaced, or the right section with the wrong number in it. This demo takes in a week of court and regulatory filings, drafts an answer from them and checks each sentence against its source. All decisions, statutes and parties are invented.

## Try it

1. Open the page. A draft about ending a tenancy is already checked, and **4 of 6 sentences flagged** appears beside it with a reason under each.
2. Press **Ingest this week's filings**. A table shows what was added, a reprint caught as a duplicate, a damaged scan and an undated notice held for review, and which old sections were replaced.
3. Press **Check citations**. Now 5 of 6 are flagged: the first sentence relies on a notice period that this week's amendment replaced.
4. Press **Draft answer**. The new amendment is the top passage, and the draft is checked the same way. The model can take half a minute, and its wording varies.
5. Press **Run evaluation**. It shows a release gate, four search methods side by side, and the claims the checker still gets wrong.

## Why it is built this way

- The checks are plain code, not a second model. Each flag names its reason and can be repeated.
- Replaced law is removed at search time, so it cannot reach a draft. Keyword or vector search alone returns it.
- A filing that cannot be read or has no date is held for a person. Guessing would put wrong law in the library.
- The test claims include ones the checker misses. It catches two of four reversed meanings, because it compares words and figures, not meaning.

## Technical details

- Python 3.11 and FastAPI, one static page. No database: the library is rebuilt from text files in `src/citecheck/data`.
- Ingestion: header parsing, damaged-text detection, duplicate detection by content hash, repeals.
- Search: BM25, vectors from TF-IDF reduced by SVD and built from the library itself, rank fusion, then jurisdiction and replaced-law filters.
- Citation checks: source exists, still in force, right jurisdiction, quoted words, figures, key-word coverage, "not", "may" against "must".
- Drafting goes to an OpenAI-compatible endpoint set by `LLM_GATEWAY_URL`. Without it the passages are quoted.
- Tests cover ingestion, the answer changing after a repeal, the planted mistakes, model output mapping and the release gate.
- The 18 questions and 27 claims are hand written and small. Scores describe this invented library only.
- Not included: a trained embedding model, OCR of page images, sign-in, saved history.

```sh
docker build -t caselaw-citation-check . && docker run -p 8080:8080 caselaw-citation-check
```

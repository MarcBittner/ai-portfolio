# upload-match-review-queue

A backend service for the part of content safety that has to be boring and dependable: files come
in from several services, each is hashed and compared with a known list, and anything that matches
waits for a person to look at it.

**Live:** https://upload-match-review-queue.demo.tanglement.ai

Every image in it is a generated abstract pattern. There is no upload box and no real content.

## Try it (about three minutes)

1. **Send the sample batch.** Ten deliveries arrive from three services. Edited copies of listed
   files go to review, unlisted files are cleared, a repeated delivery is ignored, a slow hash
   service is retried until it answers, and a broken file and a storage outage land in dead letter.
2. **Review the first match.** Press *Confirm match* without claiming: refused. Claim it as one
   reviewer, then try as the other: refused. Then decide, with a reason.
3. **Replay the storage outage** from the dead letter list. It now goes through to review.
4. **Check the audit trail,** then edit a copy of it and check again: the check points at the edited
   entry.
5. **Run the eval** to see which kinds of edit the matching survives, and which it does not.

## Why it is built this way

- **A person decides.** Code finds candidates and writes a two sentence briefing. A model may only
  reword that briefing. It never sees the file, and its wording is thrown away if it recommends a
  decision, suggests moving the file, drops the item id or states a number the code did not.
- **Nothing gets lost.** Each delivery has an idempotency key. Temporary errors back off and retry;
  permanent ones go straight to dead letter, where they stay until someone replays them.
- **Two people cannot work the same item.** A claim is a lease that expires, so an abandoned item
  returns to the queue.
- **The record shows tampering.** Each audit entry includes the hash of the one before it.
- **Limits are stated.** Cropped and mirrored copies are not matched, and the eval table says so.

## Run it

```bash
docker build -t upload-match-review-queue .
docker run --rm -p 8080:8080 upload-match-review-queue
```

Tests:

```bash
pip install -e '.[dev]'
ruff check src tests && pytest -q
```

## Technical details

- Python 3.11 and FastAPI for the service; the page is TypeScript (`web/app.ts`), compiled in the
  Docker build.
- Exact match by SHA-256. Near match by a 64 bit DCT perceptual hash, with "likely" meaning a
  Hamming distance of 10 or less.
- Lookup uses a banded index: the hash is split into 11 bands, so any two hashes within distance 10
  share at least one band exactly. Only those candidates are compared (about a quarter of a 400 item
  list). A test checks the guarantee.
- Retries: up to four attempts with delays of 2, 4 and 8 seconds on a simulated clock.
- Eval: 60 listed items under each edit, plus 300 unlisted patterns for false matches. The gate has
  a floor per edit type and a ceiling of 2% on false matches.
- Model calls go through a shared gateway (`LLM_GATEWAY_URL`). Without it, or when it is busy, the
  note is written by rule and labelled that way.
- State is in memory, one workspace per browser session. A production version would keep jobs and
  the audit log in PostgreSQL, take work from a queue such as SQS, and store the known list in an
  index built for Hamming search.

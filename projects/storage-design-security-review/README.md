# storage-design-security-review

A security review for a storage feature before any code exists. Paste a short design doc for something like a decentralized blob store. It names the parties and the trust boundaries at risk, lists the likely flaws with the sentence that shows each one, and says what to change first.

**Live:** https://storage-design-security-review.demo.tanglement.ai (three fictional designs; nothing here describes a real system).

## Try this (about 3 minutes)

1. Press **1. A public upload relay with open doors**. REDESIGN BEFORE CODING: reads are returned unchecked, anyone can upload anything of any size, success is reported after one node answers, and one shared token runs every node. Each finding quotes its line.
2. Press **2. A certified write path with one gap**. Seven controls are found in the text and one finding is left: the cache.
3. Press **3. Private sharing that is not private**. Encryption happens on the server, the signature never expires, and knowing a share's id is enough to delete it.
4. Press **4. Score the reviewer on labelled cases**. Per-flaw results on known cases, which gate the build, and on wording the rules were not written against, including what it misses.
5. Edit a design (add "Readers verify the hash") and review again to watch the finding close. Tick the optional box to have a free hosted model suggest risks outside the rules.

## Why it is built this way

- **Design time is the cheap time.** The input is prose, because that is all there is before the code.
- **Every finding points at a sentence.** A reviewer can disagree with it in seconds.
- **"We will add it later" is not a control.** A negated or deferred control counts as open.
- **Code decides, the model suggests.** The verdict comes from the rules. Model output is listed separately, dropped unless it cites a real line, and cannot change the verdict.
- **The eval shows its misses.** The known cases were written alongside the rules, so they catch regressions and say little about accuracy. The held-out set is the more honest number.

## Quick start

```bash
cd projects/storage-design-security-review
./run.sh setup
./run.sh serve     # http://127.0.0.1:8041
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no build step, no database. Container: `Dockerfile`, serves on `$PORT`, `GET /health`, 256 MB (`oracle.conf`).
- `rules.py`: ten flaw classes (read verification, write authentication, quotas, acknowledgement quorum, replay, owner-only delete, client-side encryption, membership handoff, cache keying, shared admin credentials). Each has a pattern for the attack surface, one for a closing control and one for an explicit weakness, plus a fix and a question for the author.
- `review.py`: splits the doc into numbered sentences and marks each class not in scope, covered, stated open, or silent. Critical findings, or three high ones, mean REDESIGN BEFORE CODING.
- `suggest.py`: optional model pass through the shared gateway (`LLM_GATEWAY_URL`); at most three `line | risk` rows, each checked against the line numbers.
- `cases.py`, `evaluate.py`: 21 gated cases (precision and recall at least 0.9) and 7 held-out cases that are only reported.
- Limits: pattern matching misses unusual wording and cannot judge whether a stated control is implemented correctly. Documents are capped at 8000 characters and are not stored.

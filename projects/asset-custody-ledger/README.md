# asset-custody-ledger

A small vault platform for high-value physical assets: gold bars, watches and graded cards. Partners send assets in, operations check and store them, customers see and move only their own. Every change is written to a custody ledger that cannot be edited, and who owns what, and where it is, is worked out from that ledger. An AI reads the free-text note on each intake for problems the form fields do not show; fixed rules make the decisions and a person approves them.

**Live:** https://asset-custody-ledger.demo.tanglement.ai · Fictional accounts and assets.

![Intake review, custody ledger and permission checks](docs/screenshot.png)

## Try this (about 3 minutes)

1. **Review the intake queue.** Six incoming assets are read by the rules and by the note reader. A clean bar passes. A bar 3.2 g light is flagged by the scale rule. A bar whose serial already sits in the vault, sent from an account without identity checks, is blocked. A watch passes every numeric rule, and only the note ("dial replaced", "in a hurry", "skip inspection") gives it away. The page names who found each finding: rules, text rules or the model.
2. **Hold the altered watch.** The hold is a ledger event with the findings and whether a model helped.
3. **Undo the hold.** Undo does not delete anything: it adds a reversal entry, and the watch is back to "received". The held entry stays in the history, struck through.
4. **Accept the clean bar, try the bad ones.** The clean bar is stored and shows up in Alder Capital's inventory. The blocked bar cannot be accepted at all. The watch can only be accepted with a written reason.
5. **Cross the boundary.** Seven real requests that must be refused: one customer reading or moving another's asset, a customer approving intake, a transfer to an account that has not passed identity checks, a forged token, no token.
6. **Partner webhook.** A signed intake is accepted. The same one with a wrong signature gets 401. Sending the same event again is recognised and creates nothing.
7. **Tamper with the ledger.** A copy of the ledger is edited behind the database's back; the hash chain breaks at the edited entry. The live ledger is untouched.
8. **Eval.** Per-finding precision and recall over 240 generated intake records.

Sign in as a customer (top of the page) to see the customer view: only that account's assets, transfer and shipment requests.

## Why it is built this way

- **The record is the ledger.** Owner, location and status are never stored; they are folded from the entries. A transfer or an undo cannot leave a stale field behind, and any past state can be rebuilt.
- **The database refuses edits.** Updates and deletes on the ledger table are rejected by triggers, and each entry carries the hash of the one before it, so a change made around the application is still caught.
- **Rules decide, the model reads.** Weights, serials, identity status and duplicates come from small tested functions. The model only reads the note. Its answer is kept only if the words it quotes are in the note, are not negated there ("no repairs"), and contain a cue for the kind of problem it claims. Anything else is dropped and the page says so.
- **The model cannot approve anything.** Findings put an intake in front of a person. Accepting needs a written reason when findings remain, and two findings (identity not verified, duplicate serial) cannot be overridden at all.
- **Honest about the model.** The page shows which model read the notes, or "offline rules" when none did. A small CPU model answers on this host and is often wrong; the filter above is what keeps it useful.

## Run locally

```bash
cd projects/asset-custody-ledger
./run.sh setup
./run.sh serve     # http://127.0.0.1:8032
./run.sh test
./run.sh eval
```

Set `LLM_GATEWAY_URL` to use a model; without it everything runs on the offline rules.

## Technical details

- Python 3.11, FastAPI, pydantic, SQLite in memory, one static page, no build step. Each visitor gets a private workspace (40 kept, oldest dropped) seeded identically: 3 accounts, 8 stored assets, 6 pending intakes. State is rebuilt on start.
- `ledger.py`: `events` table with sequence, subject, type, actor, role, account, payload, `reverses`, timestamp, `prev_hash`, `hash` (SHA-256 over the canonical entry). Triggers block UPDATE and DELETE; a unique index allows one reversal per entry. `project()` folds the entries that were not reversed into intakes and assets. `reverse()` refuses when a later live entry touches the same subject or asset. Timestamps derive from the sequence number so the chain reproduces.
- `rules.py`: weight tolerance, fineness (gold), serial format and duplicate, identity status, value plausibility. `text.py`: serial, weight and grade patterns; a lexicon for alteration, provenance gap and pressure with a negation window; model lines `type | quote` are validated as described above. `review.py` merges them and sets the recommendation (blocked, hold, review, verify).
- `auth.py`: HMAC-signed session tokens (role, account, workspace) and the partner webhook signature, both keyed by a per-process secret. Customers get 404, not 403, for assets of other accounts. Webhook: signature over the raw body, `x-idempotency-key`, payload validated by pydantic. Sign-in is a button for the demo; a real deployment would take the identity from an OAuth session.
- `api.py`: accept needs a reason when `hold`-level findings remain and refuses `block`-level ones; reviews are recorded with each decision, and `ai_assisted` is set when a model answered.
- `evaluate.py`: 240 records from a seeded generator, 12 injected fault types plus near-miss clean controls (negations, scratches, receipts). Gate: precision and recall at least 0.95 for each finding and the recommendation matching the injected truth. The generator shares vocabulary with the text rules, so this is a regression guard and a model reply is not scored.
- Limits: no real documents, scanners or carriers; prices are a fixed table; the model path is exercised only by mocked replies in tests plus the live walk; a single process holds all workspaces.
- Container: `Dockerfile`, serves on `$PORT`, `GET /health`, 256 MB.

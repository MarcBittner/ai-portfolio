# travel-supplier-feed-onboarding

A back-office tool for a travel agency that gets commission statements from many suppliers, each in its own shape: a hotel CSV with US dates, a cruise-line JSON in cents, a tour-operator CSV with semicolons and decimal commas. Onboarding a new supplier means working out which column is which, importing the lines, and proving the totals match what the supplier says they paid.

Here a model proposes the column mapping, code checks every part of its answer, a person can correct it, and the import reports what was accepted, what was rejected and why, and whether the supplier's total reconciles. An ops page shows what an on-call engineer would watch after shipping it.

**Live:** https://travel-supplier-feed-onboarding.demo.tanglement.ai (synthetic data only; the model is the shared free gateway and the page says which tier answered, or that none did).

## Try this (about three minutes)

1. On the home page, press **preview raw feed** next to the hotel feed, then **Propose mapping**. The model sees only the column names and the first row. Each field in the table is tagged `model`, `rules` or `you`.
2. Read the tag line: it names the tier that answered. If the model was busy or unreachable, the page says so and the header rules fill every field.
3. Press **Run import**. Eight lines come in, four are accepted. The rejected lines are listed with their reason: a duplicate, a missing reference, a commission larger than the sale, an impossible date. The commission on those lines exactly accounts for the gap to the supplier's statement total, so it reconciles.
4. Go back and run the same feed again. The second import adds nothing: bookings are unique per supplier and reference.
5. Run the **tour operator** feed. Its statement total is 15.00 EUR more than its lines add up to, with nothing rejected to explain it. The page says **HOLD: do not post**. Run the **cruise** feed for a negative commission (a clawback) held for finance review.
6. Open **Ops monitor** for import counts, reject reasons and the event stream, and **Mapping eval** for the offline scores.

## What it shows

- **The model proposes, code decides.** A mapping answer is parsed, then each pick is kept only if it is a real column in this feed and not used twice. Invented or reused columns are dropped and named on the page, and header rules fill the gap.
- **The money is code.** Amounts become integer cents (US, European and minor-unit shapes), dates are parsed from three formats, and the reconciliation is exact arithmetic on those cents.
- **The finance note is checked.** The model writes two sentences; every number in them must be one the importer computed, otherwise a fixed template is shown and labelled.
- **Reliable by default.** Imports are idempotent, a failure writes an event, and the gateway being busy degrades to rules instead of failing the page.
- **A weekly-shippable shape.** One feed, one mapping step, one importer. Adding a supplier is a sample, a few header patterns and a test.

## Run locally

```bash
cd projects/travel-supplier-feed-onboarding
bundle install
bin/rails db:migrate
bin/rails test       # 21 tests
bin/rails eval       # offline mapping score, exit code is the gate
bin/rails server     # http://localhost:3000
```

Set `LLM_GATEWAY_URL` to the shared gateway for model proposals; without it the mapping comes from the header rules and says so.

## Technical details

- **Stack:** Ruby 3.3, Rails 8.1, Hotwire (Turbo Frames for the three-step workspace, a Stimulus controller for the busy state), importmap and Propshaft, SQLite via Active Record. One container, `$PORT`, `GET /health`, about 100 MB resident; the database lives in `/tmp` and is rebuilt on start (`db:prepare` in the container command).
- **Models:** `Import` (mapping, tier, totals), `Booking` (unique on supplier and reference), `ImportReject`, `OpsEvent`. One migration.
- **Services (`app/services`):** `FeedSample` (three fictional statements and their control totals), `MappingRules` (header patterns), `MappingValidator`, `MappingProposer`, `Gateway` (one retry on HTTP 429), `Normalizer`, `Importer`, `FinanceNote`, `MappingEval`.
- **Importer rules:** a line is rejected for a missing reference, an unparseable amount or date, a non-3-letter currency, a negative gross, a negative commission, a commission above the sale, or a repeated reference in the same file. Reconciliation: statement total minus accepted commission minus the commission on rejected lines must be zero.
- **Eval:** `MappingEval` scores the header-rules baseline on the three sample feeds plus four held-out header sets, 42 fields. Measured 40 of 42; it misses the reference and date columns on the one hard feed (`Locator`, `Cruise Date`), which is where the model earns its place. Gate: 40, so a regression fails `bin/rails eval` and CI. The model path is not scored offline because it is not deterministic; its output is validated on every request.
- **Gateway:** `POST $LLM_GATEWAY_URL/v1/chat/completions`, 160 tokens for the mapping and 90 for the note, fixed prompts so repeat requests hit the gateway cache (`bin/rails prewarm` prints them for the gateway's prewarm list). `x_tier` and `x_label` are shown next to the result.
- **Tests (`test/`):** normalizers, validator (invented and reused columns, non-object answers), proposer with a stubbed model including chatty and unparseable replies, the three statements end to end, idempotent re-import, an unmapped required field, the finance-note number check, and the page flow including a refused mapping.

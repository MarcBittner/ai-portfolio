# medication-donation-platform

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Django 5](https://img.shields.io/badge/Django-5-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-336791?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A donation management platform that lets health systems donate unused medications through one portal instead of an
email thread. It is a Django API on PostgreSQL with a React 18 front end, built around the three jobs a medication
redistribution program has to get right together:

- **Structured intake.** Health systems submit donor, states, SKU, lot, expiration date, quantity and storage as
  structured records. The queue replaces the inbox as the single source of truth.
- **Working compliance logic.** All 50 states and DC have a rule row — minimum shelf life, interstate transfer
  acceptance, controlled substances, cold-chain carrier validation, donor registration and quantity range. Every
  donation line is screened against the destination state and gets an explainable pass, quarantine or reject.
  Expiration tracking runs across a 2,000-SKU catalogue and shows every active line by expiry window.
- **Partner integrations with PHI handling.** Health system, pharmacy and logistics messages pass through a PHI
  gateway: direct identifiers become keyed digests, free text is scrubbed, minimum-necessary fields are checked,
  transport encryption is verified and every message writes a hash-chained audit event. Raw identifiers are used in
  memory only and never stored.

Everything is synthetic: the SKU catalogue, the four seeded health systems and the partner messages are invented. The
state rule table is an illustrative demo dataset, not legal advice.

**Live:** https://medication-donation-platform-demo.tanglement.dev

## Try it in three minutes

Every button on the page calls the live Django API.

1. **Intake queue.** Four health system donations arrive through the portal. Press **Load sample donation** and
   **Submit donation** to add a fifth as structured data; change the donor or destination state first if you want to
   test a multi-state transfer.
2. **Compliance screening.** Press **Screen all intake donations**. Each line shows its outcome and the failing rule:
   an Ohio donation with a controlled substance and a short-dated line; a Washington-to-Texas donation with a recall
   hold, a cold-chain line recorded as ambient, an expired batch and a short shelf life; a New York-to-Hawaii donation
   rejected because Hawaii does not accept interstate donations; a California donation quarantined for an unregistered
   donor. Press **Screen now** again: unchanged input records nothing new.
3. **50-state rule explorer.** Pick any destination state and change days to expiry, interstate transfer, controlled
   substance, cold chain, recall, donor registration or quantity, then press **Evaluate rules**. New York and Ohio
   answer differently for the same 150-day line; Hawaii rejects interstate transfers.
4. **Pharmacist recertification.** Screened lines wait for a pharmacist. Try approving with the **technician** role
   first: the API refuses with `role_required` and writes a refusal audit event. Switch to **pharmacist**, then
   approve or reject a line; rule-rejected lines stay locked.
5. **Expiration and SKUs.** Five expiry windows summarise active lines, and the SKU explorer searches the full
   catalogue of 2,000 SKUs — try `Metformin`, `SKU-0007` or the **181+ days** filter, and page through the results.
6. **Partner integrations and PHI.** Press **Run partner sync** to process one health system, one pharmacy and one
   logistics message. The logistics message is rejected because it is missing the required `temperatureC` field; the
   others are accepted. Each card lists every masked PHI path, the checks and the masked payload that is stored.
7. **Audit trail.** Press **Verify hash chain**. Every submission, screening, recertification, refusal and partner
   message is an event linked to the previous hash; tampering with a stored event breaks the chain at that entry.

## Why it is built this way

- **Rules are data, decisions are reproducible.** The destination state's rule row drives the same evaluator for
  seeded donations, portal submissions and the interactive evaluator. A screening run stores every check with its
  rule code and detail, a rule version and a per-line fingerprint. Re-running on unchanged input is a no-op; changing
  a line creates a new run and resets any prior pharmacist recertification on that line, so an approval can never hide
  changed data.
- **Reject beats quarantine.** A rule can reject a line (expired, below shelf life, controlled substance, state
  refuses interstate transfer, quantity out of range) or quarantine it for a pharmacist (recall hold, cold chain not
  validated, donor registration missing). Pharmacists recertify both passing and quarantined lines, but rule-rejected
  lines are locked.
- **PHI is handled before storage, not after.** The masker walks every key case-insensitively, replaces known PHI
  fields with deterministic tokens, records the exact path and category, scrubs phone/email/SSN patterns out of free
  text, then verifies that no raw identifier from the original payload survives in the masked copy. Only the masked
  payload is persisted; tests assert the raw values never appear in a stored record or an API response.
- **The audit log is tamper-evident.** Each event stores the previous hash and a SHA-256 over the previous hash, kind
  and detail. Verification recomputes the whole chain and names the first broken event.

## Run

```
pip install -e '.[dev]'
cd web && npm install && npm run typecheck && npm test && npm run build && cd ..
pytest -q
gunicorn medication_donation.wsgi:application --bind 0.0.0.0:8080
```

The container builds the React bundle in a Node stage and serves it from Django on `$PORT`. PostgreSQL is used when
`DATABASE_URL` is set (`postgres://user:pass@host:port/db`), which is how CI runs the whole suite; the hosted demo
uses SQLite in a temp file and resets on restart. `GET /health` returns 200.

## Technical details

- Django 5 with plain views and JSON responses (no REST framework). Models: `StateRule` (51 rows), `Sku` (2,000
  generated rows), `Donation`, `DonationLine`, `ScreeningRun` (append-only results with fingerprints), `PartnerMessage`
  and `AuditEvent`. Tables are created with `migrate --run-syncdb`; no migrations directory is needed.
- `rules.evaluate(rule, facts)` is pure: it returns one outcome and eight checks (`EXPIRED`, `SHELF_LIFE`,
  `CONTROLLED_SUBSTANCE`, `RECALL_HOLD`, `COLD_CHAIN`, `INTERSTATE_TRANSFER`, `DONOR_REGISTRATION`,
  `QUANTITY_RANGE`). `service.screen_donation` hashes the donation, its lines and the rule version into a checksum;
  the same checksum returns the stored run.
- `catalog.generate()` makes 50 generics × 5 forms × 8 strengths = 2,000 SKUs with deterministic controlled, cold-chain
  and recall flags. Expiry windows are `expired`, `0_30`, `31_90`, `91_180`, `181_plus` over active lines (not
  rule-rejected or pharmacist-rejected). `GET /api/skus` joins those windows to the whole catalogue with search,
  filter, sorting and pagination.
- `phi.mask` / `phi.raw_phi_removed` implement the PHI gateway; `integrations.py` holds the three sample partner
  payloads, required-field rules per partner and idempotent processing keyed on partner + reference.
- Key endpoints: `GET /health`, `GET/POST /api/donations`, `POST /api/screen`, `POST
  /api/donations/<id>/lines/<line_id>/recertify`, `GET /api/inventory/expiry`, `GET /api/skus`, `GET /api/rules`,
  `POST /api/rules/evaluate`, `POST /api/partners/sync`, `GET /api/audit/verify`, `POST /api/reset`.
- Front end: React 18 and TypeScript bundled by esbuild into `static/app.js`; `web/lib.ts` holds small pure helpers
  tested with `node --test`.
- Deployment: one container, gunicorn with one worker and four threads, state under `/tmp`, non-root user.

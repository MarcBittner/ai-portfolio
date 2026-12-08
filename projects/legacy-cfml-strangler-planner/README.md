# legacy-cfml-strangler-planner

Scan an old ColdFusion and SQL Server application for card and health data, port one piece at a time to Node/TypeScript on Postgres, and schedule the cutovers so nothing moves during Open Enrollment.

**Live:** https://legacy-cfml-strangler-planner.demo.tanglement.ai (synthetic estate, no sign-in)

## Try this (about three minutes)

1. Open the page. **Take a card payment** is selected. The scan lists the card columns it touches (PCI), the log lines and SQL that expose them, and one value built straight into the SQL text.
2. Press **Port this module**. Code removes the card number, expiry and CVV from the insert, binds a processor token in their place, turns the interpolated value into a bound parameter, and rewrites the T-SQL (`@@IDENTITY` becomes `RETURNING`). Every step is listed.
3. Press **Ask the model for the query statement**. A model writes the one TypeScript line that runs the query; code writes the rest of the handler. Code keeps the line only if it calls the database with bound parameters, uses every parameter, keeps the placeholders, mentions no sensitive field and logs nothing. Otherwise you see the rejected draft, the reason, and the deterministic handler. The label names the model tier that answered.
4. Pick **Member profile**: the scan finds the SSN written to a log line. Pick **Enroll a member**: the port refuses, because the rules live in a stored procedure and someone has to read it first.
5. Open **Cutover plan**. Change the Open Enrollment peak multiple and the legacy node count and watch the status move from ok to warn to page. Waves are ordered by code (fix injection in place, move low-risk high-traffic pages first, then health data with shadow reads, card data through tokenization, stored procedures last) and dates skip the 1 Nov to 15 Jan freeze. **Draft the readiness note** has a model write two sentences; code rejects any id or number it invented.
6. Open **Eval** for per-class precision and recall over labelled snippets and a table of fixed model drafts the output check must keep or reject.

You can also paste your own CFML queries into the Scan tab.

## What it shows

- **Code decides, the model drafts.** What is in scope for card and health data, which waves come first and which dates are allowed are all tested code. The model writes one query statement and a note, and both are checked before they are shown.
- **Modernize one piece at a time.** A strangler plan, not a rewrite: each slice is ported, shadow-read, cut over and can be rolled back, while the legacy tier keeps serving the rest.
- **Scope reduction before migration.** Card columns are not ported to Postgres; the port binds a processor token instead, which shrinks the card-data footprint the migration would otherwise carry across.
- **Peak load is a plan input.** The legacy tier is checked against the peak multiple before and after every wave, with page and warn thresholds for the alerts.

## Run it

```bash
./run.sh setup
./run.sh serve    # http://127.0.0.1:8091
./run.sh test
./run.sh eval     # prints the tables and writes eval-report.md
```
Set `LLM_GATEWAY_URL` to use a model; without it every model step shows the deterministic result and says so.

## Technical details

- Python 3.11, FastAPI, one static page; state in memory, no database. Container listens on `$PORT`, `GET /health`.
- `cfml.py`: regex scan of `cfquery`, `cfqueryparam`, `cfstoredproc` and `cflog` against a data dictionary (`samples.py`) that tags columns PCI, PHI or PII. Findings: `sql-injection` (a `#expr#` left in the SQL text), `sensitive-in-log`, `tsql-construct`, `stored-proc`.
- `tsql.py`: TOP to LIMIT, NOLOCK removed, ISNULL to COALESCE, GETDATE to now(), `dbo.` dropped; `reduce_pci_scope` drops card columns from an INSERT and renumbers the placeholders.
- `port.py`: binds interpolations in order of appearance, builds the handler, and `check()` validates a model draft (bound parameters, parameters used outside string literals, no sensitive identifiers, no logging, one statement only).
- `plan.py`: wave rules, cutover dates (no cutover 1 Nov to 15 Jan, none on Friday to Sunday), capacity as peak rps over nodes times rps per node.
- `narrate.py`: the note is kept only if every cited id was supplied and every number is in the facts.
- The eval uses 13 labelled snippets written apart from the five sample modules and 9 fixed drafts; the gate fails the build if any is wrong. The scanner is regex based on purpose and does not parse full CFML.
- Model calls go through the shared gateway; the free CPU tier is slow (10 to 60 seconds) and small, which is why the model is asked for one statement and one short note, both checked.

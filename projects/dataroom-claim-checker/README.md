# dataroom-claim-checker

An agent that opens a deal data room it has never seen, works out what each file is, and checks every claim in the management deck against numbers it computes itself. Where the deck is wrong it says so and shows which definition would have produced the deck's figure. Where the room cannot answer, it says that instead of guessing.

The room is synthetic and deliberately messy: a billing export with dollar signs, bracketed negatives, mixed date styles, a duplicated row, a footer total and an impossible month; a wide P&L with one column per quarter; a JSON account list that spells company names differently; a tab-separated receivables list with one unreadable amount; and a deck of nine claims.

**Live:** https://dataroom-claim-checker.demo.tanglement.ai

## Try it (about three minutes)

1. **Show what ingestion did.** Each file is read without being told its layout. The billing column holding customer names is called "Entity", which is not a name the reader knows; it is found by elimination and says so. Three rows are set aside with reasons, one duplicate is collapsed.
2. **Run diligence.** Nine claims are checked. Four are confirmed, three contradicted, one needs review, one cannot be checked. Click the net revenue retention row: the deck says 124%, the computed value is 109.8%, and the 124% appears only if the two customers that left are dropped from the base. Click the receivables row: it holds unless one unreadable invoice is above $17,263.
3. **Look at the trace.** Every step is a tool call with arguments and a result. A reconcile subagent works in its own context and hands back one line. The summary writer sees a ledger a fraction of the trace's size.
4. **Ask.** Four guided questions. "Which segment has the most MRR?" becomes a read-only SQL query. "What is the CAC payback period?" gets no answer, because the room has no sales spend. Press *Run DROP TABLE billing* and watch it refused. Tick *model plans the tool call* to let a free language model choose the tool; the page says which model tier answered and falls back to rules if its call is invalid.
5. **Eval.** Press *Run eval* (all classes pass), then *Break it: stop collapsing duplicates*. ARR jumps by $2.5M, a claim flips and the gate blocks.

## Why it is built this way

- **The model never produces a number.** Every figure is computed by tested code and carries its formula and source rows. A model can route a question or write the summary; code rejects any summary that states a number not in the findings.
- **Unknown files are the normal case.** Layout, delimiter, encoding, column meaning and name spellings are inferred; anything that cannot be read is set aside with a reason, never dropped silently.
- **"Cannot verify" is a verdict.** A claim with no data, or one an unreadable row could flip, is reported as such, with the size that would flip it.
- **Evals protect against the quiet failures.** Per-class numbers, plus a check that re-formatting the same data (column order, header names, line endings, delimiter, row order) does not change a metric.

## Run it

```bash
cd projects/dataroom-claim-checker
./run.sh setup
./run.sh serve        # http://127.0.0.1:8020
./run.sh test
./run.sh eval         # offline; exit code 1 if the gate blocks
./run.sh eval --variant no_dedupe
```

Set `LLM_GATEWAY_URL` to the shared free model gateway to enable the model paths. Without it everything runs offline and produces the same numbers.

---

## Technical details

**Stack.** Python 3.11, FastAPI, in-memory SQLite, one static page. One container, 256 MB, listens on `$PORT`, health at `GET /health`.

**Ingestion** (`ingest.py`). Bytes are decoded (UTF-8 with or without BOM, then Latin-1), the delimiter is sniffed from the first lines, and each column is scored against concepts (customer, period, amount, segment, days, id) from header words and value shapes together. A text column left over after period and amount are found is taken as the customer by elimination. Files are classified by what they contain: billing (customer + period + amount), wide P&L (two or more quarter headers, unpivoted), receivables, accounts. Money accepts `$`, thousands separators and bracketed negatives; months accept `2025-03`, `Mar-25`, `03/2025`. Exact duplicate billing lines collapse; blank, footer and unreadable rows are quarantined with line number and reason. Company names are matched after lowercasing and removing punctuation and suffixes (inc, llc, ltd, group).

**Deterministic core** (`metrics.py`, `artifacts.py`). ARR, growth, net and gross revenue retention, logo retention, concentration, gross margin and receivables aging return an `Artifact` (value, unit, formula, source lines, notes). Float totals use `math.fsum`. `compose` evaluates `+ - * /` over artifact ids and numbers through an AST whitelist.

**Claims** (`claims.py`). Deck lines are mapped to metrics by rules; the comparator (above, under, about) is read from the words next to the number. A contradicted retention or ARR figure is re-computed under alternative definitions (churned customers dropped, duplicates kept); if one reproduces the deck number, the verdict says so. Quarantined rows that could change a confirmed verdict turn it into "needs review" with the flipping size.

**Harness** (`harness.py`). Tool registry with parameter docs: `list_files`, `inspect_schema`, `metric`, `check_claim`, `sql`, `compose`, `reconcile`. Calls are validated; an unknown tool or bad argument is recorded as a rejected step. Each run has a step budget. `reconcile` is a subagent with its own budget and trace that returns a verdict line. Compaction keeps one ledger line per claim and reports character counts before and after. The ledger is what the summary prompt receives.

**Model use** (`llm.py`, `gateway.py`). Two places: choosing a tool call for a free-form question (JSON validated against the catalog, then the SQL validator; rejected calls fall back to the rule router with a visible note) and writing a three-sentence summary (rejected if it contains any number not present in the ledger). Calls go to the shared gateway; the page shows the tier label for any answer from a small or fallback model.

**SQL** (`sqltool.py`). One `SELECT`/`WITH` statement, no comments, banned keywords refused, and a SQLite authorizer that denies everything except reading the four exposed tables. 40-row limit.

**Eval** (`evalrun.py`, `eval/baseline.json`). 48 cases in six classes: ingestion, metrics, claim verdicts, invariance (five re-formattings of the billing file), SQL, safety. The answer key is written from the fixture's design arithmetic (for example 725k / 660k for retention), not read from the code under test. The gate fails if any class passes fewer cases than the baseline. Variants `no_dedupe`, `no_paren_negative`, `survivors_nrr` and `no_entity_norm` each turn a different class red.

**API.** `GET /health`, `/api/room`, `/api/artifacts`, `/api/eval?variant=`; `POST /api/diligence`, `/api/ask`, `/api/sql`, `/api/compose`.

**Limits.** Synthetic data, one fixture family: the deck-line rules and the concept lexicon are tuned to it, and a new document type needs a new rule. The page is plain JavaScript, not a React app, to keep one small container. Free-model answers on the CPU tier are slow and short.

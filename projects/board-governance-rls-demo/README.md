# board-governance-rls-demo

A small governance workspace for nonprofit boards, built the way a production system should start: each organisation's data is walled off from the others, login needs a one-time code, every change is written to a tamper-evident log, and an AI turns meeting transcripts into minutes whose action items point at the exact line that produced them.

**Live:** https://board-governance-rls-demo.demo.tanglement.ai (fictional organisations, no real data)

## Try this (about three minutes)

1. **Sign in.** Pick *Maya Chen* (chair of one board). The password is shown on the page. The next step asks for a one-time code: press *Show my authenticator code*, or press *Try a wrong code* first to see a refusal land in the audit log.
2. **Generate minutes.** Open *Board meeting, Q4* and press **Generate minutes**. Four action items and two decisions appear. Each carries a link such as `[L5]` that jumps to the transcript line it came from. The summary says whether a model or plain code wrote it.
3. **Reject and undo.** Accept one item, reject another, then press **Undo**. The item returns to its previous state. Open the **Audit log** tab: each step is there, marked AI-assisted, with a hash chain that verifies.
4. **Hit the wall.** Press **Try to read it** under *Cross-tenant probe*: the other board's meeting exists, but you get the same "not found" as for an id that does not exist. Sign out, sign in as *Grace Liu* (a funder): she sees only the meetings the chair shared, not the confidential one.
5. **Check the evidence.** The **Security sheet** tab runs 27 probes live (cross-tenant reads, role limits, MFA, lockout, audit tampering). The **Eval** tab shows how well the extraction matches a hand-written answer key, including the things it misses.
6. **Paste your own.** As a chair or secretary, add a meeting from the sample text. It contains a line that tries to hijack the summariser; the action items are unchanged.

## Why it is built this way

- **The model writes prose; code owns everything that matters.** Owners, due dates, decisions and permissions come from tested code. The model (through the shared gateway) only drafts a short summary, and the page keeps it only if every `[L#]` it cites exists and every number it states is in the transcript. If a small fallback model answered, or nothing did, the page says so.
- **The database enforces isolation, not the UI.** `supabase/migrations/0001_foundation.sql` is a Postgres migration for Supabase: row-level security on every table, role checks, a trigger that limits what a member may edit, and an audit log that hashes each entry into the previous one. The running demo uses an in-memory copy of the same rules so it needs no database; `./run.sh pg` applies the real migration to a throwaway Postgres and runs the same probes against it.
- **Not found beats forbidden.** A row you cannot see is reported as missing, so ids leak nothing about other organisations.

## Run it

```bash
./run.sh setup
./run.sh serve    # http://127.0.0.1:8040
./run.sh test
./run.sh eval     # prints the table and writes eval-report.md
./run.sh pg       # needs Docker: migration + policy probes on real Postgres
```

Set `LLM_GATEWAY_URL` to use a model. Without it everything works with deterministic text.

## Technical details

- Python 3.11, FastAPI, SQLite in memory, one static page. Each visitor gets their own workspace (header `x-workspace`, at most 40, one hour); nothing a visitor does is visible to another.
- `store.py`: every read and write goes through `Repo`, built for one principal. Visibility is `own org OR (shared AND grantee of the caller's funder org)`, applied to meetings and, through them, to transcript lines, decisions and items. Writes need chair or secretary and the caller's own org; sharing is chair only; a member may only toggle `done` on an item they own. The audit log is per organisation, hashed (`sha256(prev || fields)`), and readable by the chair only.
- `auth.py`: PBKDF2 password check, RFC 6238 TOTP (SHA-1, 30 s, 6 digits, one step either side; the RFC test vectors are in the tests), five failures lock an account for a minute. A password-only session token never resolves to data. The page offers a "demo authenticator" because the accounts are synthetic; it is not part of a real deployment.
- `minutes.py`: sentence-level cues for action items ("I will", "Name will", "Name, can you", "Action: Name to") and decisions ("motion carried", "resolved:", "agreed", "approved"); due dates from "by 28 November", "by Friday", "by end of month", "before the next meeting". A name that is not a member of the organisation produces a flagged item with no owner, and such an item cannot be accepted.
- `evaluate.py`: 5 synthetic meetings, 15 gold action items, 6 gold decisions, plus 6 known good and bad summaries for the guard. The gate is item precision >= 0.95, item recall >= 0.80, owner and due accuracy >= 0.95, decision recall 1.0, decision precision >= 0.80, guard 1.0. Current recall is 0.867 and decision precision 0.857: "has taken on" and an unowned imperative are missed, and a past-tense "agreed" is read as a decision. The numbers measure this extractor on these transcripts, not real meetings, and a test breaks the extractor on purpose to show the gate can fail.
- `sheet.py`: the 27 probes run against a fresh workspace on each call, so they never change what a visitor sees. `supabase/tests` holds 18 of the same probes for Postgres (the SQL-only ones), plus a check that editing an audit row breaks the chain.
- Not built: TOTP replay protection, key rotation, real Supabase Auth, an independent penetration test. The front end is plain JavaScript, not React.
- Deploy: Dockerfile, `$PORT`, `GET /health`, 256 MB.

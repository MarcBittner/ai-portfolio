# MySQL to RDS cutover rehearsal

Moving a production database from your own hardware to AWS has two questions: will the switch lose anything, and if it goes badly, can you get back without losing what arrived in the meantime? This demo answers both by doing it, on two real database servers, while an app keeps writing.

Live: https://mysql-rds-cutover-rehearsal.demo.tanglement.ai

## Try it (about 3 minutes)

1. Open the page. A worry is already typed in: "can we go back without losing sign-ups?" Press **Read my worry and rehearse it**.
2. The model picks which failure to create. Here it should be a missing way back: the switch itself passes, then the rollback check fails and says how many sign-ups going back would lose.
3. Click **A forgotten cron job on the old box keeps inserting rows**. The job has admin rights, so read-only does not stop it. The rehearsal notices the old server moved after the freeze and aborts before the app is repointed.
4. Press **Or just run a clean cutover** for a GO.
5. Under the result: the model's own read of the step log (marked agrees or disagrees), a short note to the client, and the runbook with an Ansible playbook.
6. Click **Will the AWS bill be higher?** to see it decline: nothing is run.

## Why it is built this way

- **The servers decide.** GO or NO-GO comes from replication positions, row checksums and a list of every sign-up the app was told was saved. The model never sets the verdict.
- **The model does the reading and writing.** It turns a worry in plain words into one of five failures, diagnoses the log without being told what was injected, and drafts the client note. Answers outside the allowed list, and notes containing numbers that were not measured, are thrown away.
- **Rollback is part of the pass.** A cutover that works but cannot be undone is a NO-GO.
- **Labels are honest.** The page shows which model tier answered, or that none did.

## What it does not do

- It runs MariaDB on both sides, not Oracle MySQL or a real RDS instance. GTID syntax and the RDS stored procedures differ; the generated runbook uses the RDS for MySQL forms and has not been run against AWS.
- The data is fictional and small (3,000 supporters). Timings show ordering, not what a large database would take.

## Technical details

Python 3.11, FastAPI, one static page. Two `mariadbd` processes in one container (loopback only, about 110 MB each), reset before every rehearsal.

Sequence: preflight (`information_schema`: non-InnoDB tables, tables without a primary key) → `mariadb-dump --single-transaction --master-data=2 --gtid` → GTID replication → `read_only` on the old server → `MASTER_GTID_WAIT` → old server's position unchanged → `CHECKSUM TABLE` → reverse replication → repoint → rollback check → rollback. A failure before the repoint reopens the old server.

| failure created | how | what catches it |
|---|---|---|
| `replica_lag` | `MASTER_DELAY=60` | GTID wait times out |
| `data_drift` | an update made directly on the new server | table checksums differ |
| `straggler_writer` | an admin account inserts after the freeze | old server's GTID position moved |
| `no_rollback_path` | reverse replication is skipped | old server is missing acknowledged writes |

Run locally:

```
docker build -t cutover . && docker run -p 8080:8080 -e LLM_GATEWAY_URL=<openai-compatible url> cutover
```

Without `LLM_GATEWAY_URL` a keyword reader picks the failure and the client note is the measured facts.

Tests: `pip install -e .[dev] && pytest -q`. The end-to-end tests create every failure on real servers and need `mariadb-server` installed; they are skipped otherwise. The keyword reader is evaluated on 16 labelled worries; the gate is zero wrong picks (saying "unknown" is allowed). The model's table is available in the page.

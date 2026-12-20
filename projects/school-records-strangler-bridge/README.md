# school-records-strangler-bridge

A school-records product has an old application that is in daily use and a new service that has to take over its routes without a big-bang cutover. This demo shows the safe way to move one route: run the new service quietly beside the old one, compare answers, fix the differences, switch, and keep a rollback.

## Try this (about 3 minutes)

1. Sign in as **mr.gold** (a teacher). The page shows how the old session becomes a short-lived token with scopes and a roster.
2. Leave the route on **old app only** and read **S100**. Mr. Gold sees a student who is not on his roster, including the guardian's email. This is the defect the migration has to fix.
3. Switch to **shadow** and read S100 again. The old app still answers, and the comparison says the new service would have refused.
4. Sign in as **ms.rivera** and read **S101** in shadow mode. The comparison shows a real data difference: a reading level of 800 in the new store against 810 in the old one, from a bad backfill.
5. Switch to **new service answers**. Ms. Rivera gets the guardian email masked. Sign in as **dir.patel** (district admin) and the names, birth dates and email are absent.
6. Switch back to **old app only**: that is the rollback. The audit trail lists every read.

## Why it is built this way

- **One route at a time.** Each route has a mode: old, shadow, new. Shadow gives evidence before anyone depends on the new path.
- **Differences are findings.** A field difference points at the migration; an access difference points at a policy the old app never enforced.
- **Identity is translated, not shared.** The facade maps an old session to a scoped token, so the new service never sees old session ids.
- **Student data is minimised by role**, and every read is written to an audit trail.

## Run locally

```bash
cd projects/school-records-strangler-bridge
./run.sh setup && ./run.sh serve   # http://127.0.0.1:8071
./run.sh test
```

## Technical details

- Python 3.11, FastAPI, one static page, no database. State is in memory and resets on page load. `GET /health`.
- `legacy.py` is the old app: opaque sessions, flat string-typed columns, no per-student check. `modern.py` converts to typed fields, issues tokens (role to scopes), enforces roster access and masks or drops personal fields. `router.py` holds the route modes, the shadow comparison and the audit list.
- The students, users and the S101 backfill difference are made-up seeded data; no real student records are used.
- Shadow comparison covers field values on the readable path and access decisions. Fields the new service hides on purpose are not counted as differences.

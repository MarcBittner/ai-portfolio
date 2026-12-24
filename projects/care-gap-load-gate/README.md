# care-gap-load-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://care-gap-load-gate-demo.tanglement.dev

![a held claim file on the load screen](docs/screenshot.png)

Primary care practices phone patients who are due for a test or a visit, and they work from a list built each night out of health plan claim files. If a file is broken, the list is wrong and staff call people who already had the test. This app checks each file first, keeps yesterday's list in place when a file looks wrong, and says whether the fix is a setting, a resend or new code. All practices, patients and claims are invented.

## Try it

1. Press **Reset sample data**. The top card reads *Care lists are current*.
2. Choose **Lab renamed its A1c code** and press **Run the load**. The file is **held**, and the page shows how many patients would have stayed on the call list by mistake.
3. Press **Map HBA1C-POC to A1c test and replay**. The same file now passes and is **published**, with no code change.
4. Go back with **Back to all loads**, choose **File cut off part way**, press **Run the load**, then **Reject file and request a resend**.
5. Press **Compare rebuilds** on the first page. It reads *0 rows differ* and shows the time for a full rebuild and for the faster nightly one.

## Why it is built this way

- A file is judged by what it would do, not only by its shape. It is merged inside a database transaction, the care lists are rebuilt, and everything is rolled back if a list would jump or any other check fails.
- Each claim row has its own key, so a file sent twice adds nothing.
- A night's load rebuilds only the patients in the file. A full rebuild of the same rows has to give the same answer, and both a test and a button compare them.
- Most bad nights do not need new code. Each held file is labelled as a setting, a resend or a code change, so the smallest safe fix is tried first.

## Technical details

- Python 3.11, Django 5 with server-rendered templates, PostgreSQL 15. Files are loaded with `COPY`; the merge and the care list rebuild are set-based SQL, over 6,000 patients and about 144,000 claim rows.
- One code path runs every load. A database advisory lock allows one writer at a time.
- `/health` checks the database. `/metrics` gives load counts by status, open items by measure and the last load time.
- One Docker image with its own PostgreSQL, or set `DATABASE_URL` to use another. Sample data is loaded when the image is built. Visitors share one copy.
- Tests (pytest against a real PostgreSQL): each file type, no change to the lists after a held or repeated file, replay after mapping, full and partial rebuild match, reset, page actions, CSRF.
- Not included: sign-in, a scheduler, real claim file formats, a rule for reversed claims (that file is held on purpose).

```sh
docker build -t care-gap-load-gate . && docker run -p 8080:8080 care-gap-load-gate
```

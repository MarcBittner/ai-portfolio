# course-content-drift-review-desk

Training content goes stale quietly. A pricing lesson still says $49 after the price became $59; a sales roleplay still promises a 14-day trial; a support playbook quotes last year's refund window. This desk finds every claim like that, drafts the corrected sentence, and holds it for a person to approve before any lesson changes. Every course, lesson and number is invented.

**Live:** see the link in the repository's project list.

## Try this (about three minutes)

1. **Press Scan lessons.** A background job reads seven lessons and roleplays and queues nine suggestions. The lesson that already says "30-day free trial" is not flagged.
2. **Read one suggestion.** The struck-through words are the stale claim, the green ones are the draft. The line under it says how the draft was made.
3. **Press Draft with a model** on any suggestion. A small language model rewrites the sentence. If it drops the new value, the desk rejects its answer and keeps the rule-based edit, and says so.
4. **Approve** one and **Reject** another. Open the course below: approved text changed, rejected text did not. The decision shows under Activity.
5. **Change a fact.** Set the list price to 69 and save. The job runs again and the lesson you just fixed comes back with $59 to $69.

## What it shows

- **A feature owned from the database to the screen.** Django models and ORM, a GraphQL read model and an approve/reject mutation, a REST endpoint for the scan, and a React and TypeScript review screen with a word-level diff.
- **Background work with a record.** Scans run in a job queue; each job's status and result are stored and shown.
- **Catching problems before customers do.** An approval refuses to overwrite a lesson that changed since the draft was made, and a decision cannot be made twice.
- **Tests as the safety net.** 19 tests cover drift detection, sentence boundaries in roleplay scripts, approve, reject, conflicts, the model guard, GraphQL and the REST endpoints; the container build runs them and fails if one fails.

## Run it locally

```bash
cd projects/course-content-drift-review-desk
pip install -e ".[dev]"
pytest -q && ruff check src tests
(cd frontend && npm install && npm run build)
STATIC_DIR=frontend/dist PYTHONPATH=src python -m desk.boot && PYTHONPATH=src gunicorn drift_desk.wsgi --bind 127.0.0.1:8080
```

## Technical details

- **Back end:** Django 5 with SQLite, `graphene-django` for the GraphQL schema (`desk/schema.py`), plain Django views for the REST calls, WhiteNoise serving the built front end. The tables are created with `migrate --run-syncdb` at start and seeded with the invented content; **Reset demo** reseeds.
- **Drift detection:** each fact is a name, a current value and a regular expression with one capture group (`desk/services.py`). A lesson is stale where the captured value differs. The suggestion stores the whole sentence before and after, so approval is a guarded replace of that sentence.
- **Job queue:** `desk/jobs.py` is a database-backed queue with one worker thread, chosen to fit a 256 MB container. The handler is a plain function, so moving it to Celery with a broker is a decorator and a settings change; the demo does not run Celery.
- **Model drafts:** `desk/services.polish` calls the shared language-model gateway. The answer is accepted only if it contains the new value, is one line and is short; the label shows which tier answered, and a small-model or offline answer is marked as such.
- **Front end:** React 18, TypeScript (strict), Vite. State is one reducer; the diff is a longest-common-subsequence word diff (`src/diff.ts`).
- **No login, no cookies:** CSRF protection is off because nothing is authenticated; do not copy that into a product.
- **Deploy:** multi-stage Dockerfile (Node build, Python runtime), listens on `$PORT`, `GET /health` returns 200, one gunicorn worker with four threads.

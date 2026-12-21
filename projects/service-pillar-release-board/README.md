# service-pillar-release-board

![Booking, release gates and delivery board](docs/screenshot.png)

A home-services platform has several jobs that must all stay up: matching a customer to a professional, scheduling the visit, taking payment and sending messages. This is a small Django backend for those four jobs, with two things around it that a platform team lives with: a release gate for each platform pillar, and a board that shows where delivery work is waiting.

**Live:** https://service-pillar-release-board-demo.tanglement.ai · all data is fictional and resets on request.

## Try this (about three minutes)

1. **Book a cleaning.** Press **Book**: the closest professional with a free slot is chosen, a payment is authorized and two messages are written. Press **Book** again with the same request key: nothing is booked or charged twice. Change the key and book hour 9 until it is full; the next customer is waitlisted and not charged.
2. **Release gate.** Five pillars, six checks each. Payments is blocked by coverage, a critical vulnerability and an unscanned image; comms by a red test job and flaky tests. Matching and scheduling can release.
3. **Delivery board.** Review is the bottleneck and most of the waiting is on one security review. Move items along; a column at its limit refuses the move and says why.

## Why it is built this way

- A retried request must never charge twice, so a booking is keyed on the caller's request key.
- One failing pillar blocks that pillar only, so the rest of the platform keeps shipping.
- Limits on work in progress are what make a bottleneck visible instead of hidden in a long list.

## Run it locally

```bash
cd projects/service-pillar-release-board
pip install -e ".[dev]"
PYTHONPATH=src python -m django migrate --settings=pillarboard.settings
PYTHONPATH=src python -m pillarboard.seed
PYTHONPATH=src gunicorn pillarboard.wsgi --bind 127.0.0.1:8080
pytest -q
```

## Technical details

- **Stack:** Python 3.11, Django 5 (ORM, migrations, views, templates), gunicorn, one page. The demo keeps data in SQLite inside a 256 MB container; the ORM code has no raw SQL, so it moves to PostgreSQL by changing `DATABASES`.
- **Delivery:** `.github/workflows/projects-ci.yml` runs ruff and pytest on GitHub Actions; `Dockerfile` builds the image the host runs. `GET /health`, `$PORT`.
- **Endpoints:** `POST /api/book` (`customer`, `zip3`, `hour` 7-18, `idem_key`), `GET /api/gate`, `GET /api/plan`, `POST /api/move`, `POST /api/reset`.
- **Matching:** same area first, then rating; one slot per professional per hour is a database constraint.
- **Gate:** tests pass, coverage at least 80 percent, no critical vulnerabilities, flaky tests at most 2 percent, image scanned, migration reversible.
- **Limits:** doing 4, review 3, release 2.

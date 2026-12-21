# Practitioner problem to launch desk

You talk to independent health practitioners. They tell you what eats their week. This desk turns those calls into a decision: which problem is worth building, what to ship first, and what to write down once it is live.

## Try it (about three minutes)

1. Read the three sample customer calls and press **Find the problems**. Or paste your own notes, one call per paragraph.
2. Each problem shows how many practitioners raised it, the hours a week it costs, their own words, and the question to ask on the next call.
3. Press **Evaluate this one**. Change the price, adoption, hourly value or build-day cost. The verdict (build, probe or skip) updates with the reasons beside it.
4. Read the one-week slice, the design details that are not optional, and the stop condition. After launch, write what you saw and decide to keep, change or stop. Entries can be undone for a few seconds.

## Why it is built this way

- A problem is not worth building because it sounds good. It has to be raised by most of the practitioners you spoke to, save more than the price, and pay back its build cost quickly.
- A model rewrites the top problems in the practitioner's own words, and the page says which model answered or that offline rules did. The decision itself is plain arithmetic you can read.
- The log is the loop: ship, observe, decide.

## Technical details

- Django 5 with Django REST framework; SQLite here, Postgres is the same ORM. Single page, no front-end build.
- `core/analysis.py` holds the extraction and scoring; `core/llm.py` calls the shared free LLM gateway (`LLM_GATEWAY_URL`) and falls back to offline rules.
- `GET /health`, `GET /api/interviews`, `POST /api/extract`, `POST /api/score`, `POST /api/brief`, `GET|POST /api/log`.
- Tests: `pip install -e .[dev] && pytest`.

# Customer data landing desk

Live: https://customer-data-landing-desk.demo.tanglement.ai (the guided tour takes five steps)

A new enterprise customer sends HR, cost centre, travel booking, card and expense files. The desk takes them to a weekly spend report: it maps the columns, asks a person about the ones that could be two things, builds SQL models in dependency order, and builds nothing downstream of a failed check. The customer and all figures are made up.

- Column mapping: proposed from column names with a confidence; below 85% a person decides.
- Checks: one source per field, unique ids, rows and totals against the sender's, known currency, air charges matched to bookings, every cost centre rolls up, every row belongs to a known employee.
- Report: spend by business unit and category in USD, counted once; claims also paid by card are listed.
- Monitoring: a short, late or renamed file holds the report.
- Handover document: data delivery, hierarchy mapping, scheduled reporting, monitoring and the decisions taken.

FastAPI and Python with SQL models run in SQLite. No model is called and nothing is stored on the server.

Run: `PYTHONPATH=src uvicorn landing.api:app --port 8080`. Test: `pip install -e '.[dev]' && pytest -q`.

# Island programme board

One delivery plan for several national AI programmes. All countries, dates, money and rules are made up.

Live: https://island-programme-board.demo.tanglement.ai

- One playbook of compute, data, application and approval steps, scheduled per country with its dependencies.
- A late step moves go-live only when it has no spare time; each approval shows the date it is needed by.
- Invoices follow their milestones, so a delay shows which quarter the money moves to and what it does to margin.
- Recovery options appear only when they would bring go-live forward, with their cost.
- Shows the weeks a regional specialist team is needed in two countries, writes a steering note, and adds a new country from the playbook.

Python 3.11, FastAPI, no database: each answer is computed from the request.

```
pip install -e '.[dev]' && pytest && ruff check .
uvicorn board.api:app --port 8080
```

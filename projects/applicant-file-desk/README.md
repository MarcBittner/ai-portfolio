# Applicant file desk

Reads the documents in a rental application (pay stubs, bank statement, benefits letter, gig payout statement, offer letter), checks them against each other, and sends what it cannot confirm to a person with the question to ask. It never declines anyone. Each figure it reads is shown with its line.

All people and documents are made up. No language model is called; the reading is done by written rules. Nothing is stored.

## Use it

Pick a made-up applicant, press **Check file**, change a figure and check again. **Guided tour** walks through it. **Measure** runs 42 labelled files and reports what passed that should not have; switch a check off to see what it was catching.

## Limits

- Documents forged so that all of them agree pass. Catching that needs the employer or the bank.
- Text only: no PDF or photo reading.
- Numbers written the European way are not read; those files go to a person.
- The measured files are made up, so the numbers are a regression check for the rules.

## Run

```
pip install -e '.[dev]'
pytest -q
PYTHONPATH=src uvicorn filedesk.api:app --port 8080
```

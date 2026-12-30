# Discovery to scope

Notes from a first client call become a small first build: what software should do, what a person keeps,
what to ask next, how many days it takes and a scope of work that a person approves.

All clients are invented. There is no AI model in it: the notes are sorted by fixed rules.

## Try it

1. Open the page. A made-up property repair firm is already read.
2. Press **Start the guided tour**.
3. Tick a task with no numbers: approval is refused until both are filled in.
4. Approve, then change anything: the approval is withdrawn.

## How it works

| Part | Rule |
|---|---|
| Task | a note line with a verb such as "types", "checks" or "sends" and an amount of work |
| Who does it | words of judgement stay with a person; sending, paying, quoting, calling and chasing need a person's approval |
| Hours | times a month × minutes each, or the hours in the note; a missing number is asked, never guessed |
| Savings and days | planning assumptions in `engine.py`, shown on the page |
| Approval | the server signs the scope; the text is only served for exactly that scope |

The rules read plain English with one fact to a line and will miss other phrasings. Every guess can be changed on the page.

## Run

```
pip install -e '.[dev]'
pytest
python -m uvicorn scopedesk.main:app --app-dir src --port 8080
```

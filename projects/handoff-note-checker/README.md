# Call note checker

A phone agent takes the first part of a mortgage call. This writes the note the loan officer gets, and
refuses any figure the caller did not say. All calls, people and limits are made up.

**Live demo: [handoff-note-checker.demo.tanglement.ai](https://handoff-note-checker.demo.tanglement.ai)**

## What a visitor can do
- Pick or edit a call and get a note: each figure beside the caller's words, limits checked, what is still to ask.
- Read every tool call and the messages behind it.
- Make the model invent an income, or a tool time out, and watch the loop recover.
- Run two reader versions on the labelled calls and see the ship or hold verdict.

## How it works
A tool-use loop (`loop.py`) with three tools. `record_fact` accepts a figure only with a quote from the caller
that contains it. `check_program` reads limits with SQL and does the arithmetic. `submit_note` hands over.
The quote check cannot catch a real figure that was later corrected, so `evals.py` scores labelled calls
and gates a new version. One agent is enough here: the steps are short and share one transcript.

## Model
The hosted page calls no model: `reader.py` holds fixed rules that answer in the Messages API format, so it
needs no key and costs nothing. `claude.py` runs the same loop and tests on Claude with the Anthropic SDK
(streaming, tool use, prompt caching) when you give it a key. Its test uses a fake client.

## Limits
The built-in rules read figures written in digits (`$450,000`, `610k`), not in words. Program limits and rates
are invented. It makes no credit decision. Nothing is saved.

## Stack
Python 3.11, FastAPI, SQLite, plain JavaScript.

## Run
```
pip install -e '.[dev]'
pytest
python -m handoffnote.evals
uvicorn handoffnote.api:app --app-dir src --port 8080
```

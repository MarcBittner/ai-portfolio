# Plant fix know-how desk

A phone-first tool for a factory floor. A technician names the machine and the symptom and
gets the past fixes, safety step first. After a repair they type or dictate what happened,
and it is sorted into fields with the gaps asked. For a new site it reads a maintenance
work order export, says which rows it cannot use, and shows which machines' know-how
sits with one person.

**Live demo: [plant-fix-knowhow-desk.demo.tanglement.ai](https://plant-fix-knowhow-desk.demo.tanglement.ai)**

The plant, people, notes and work orders are invented. Matching is by shared words, with no
AI model. Added notes stay in the visitor's browser; the server stores nothing.

## Stack

Python and FastAPI, one static page.

## Run it

```
pip install -e .
uvicorn fixdesk.api:app --port 8080
```

## Test it

```
pip install -e '.[dev]' && pytest
```

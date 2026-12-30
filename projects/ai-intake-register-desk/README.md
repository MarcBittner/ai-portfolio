# AI intake and register desk

A utility's teams ask to use AI. The desk sorts each request into a risk level and a review lane, names the reviewers and the evidence they need, refuses an approval while evidence is open, and writes a register summary for a regulatory report.

All requests, teams and review rules are made up for this demo. They are not legal advice and do not restate any regulation.

## Use it
Open the page and press **Take the tour**, or:
1. Pick an example and press **Sort this request**.
2. Press **Approve** before ticking the evidence, to see the refusal.
3. Press **Write the regulatory report**.

## Technical details
- Python 3.11, FastAPI, one static page. The rules are in `src/intake_desk/engine.py`; no language model is used.
- The server stores nothing. The register is kept in the visitor's browser and holds up to 30 requests.
- No login and no database.

## Run
    pip install -e '.[dev]'
    pytest
    uvicorn intake_desk.api:app --port 8080

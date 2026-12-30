# Answer claim review desk

A small tool for a software expert who checks AI answers. Open an answer, mark each claim accurate, wrong or unsupported, run the check where there is one, and get the review compared with a reference review and written up as feedback (text or JSON).

All questions, answers and code are made up, and the faults are deliberate. The reference review was written with the demo, not collected from experts. Nothing is stored and no model is called.

## Run

    pip install -e ".[dev]"
    uvicorn claimdesk.api:app --app-dir src --port 8080
    pytest

The checks call fixed functions in `src/claimdesk/snippets.py`. No text from a visitor is ever run.

# Stack coverage desk

For a security lead who owns many software stacks of different ages: which protection layers are missing, which systems card rules reach, what fits into this quarter, and what to tell the board. The page also gives a first pass over a cloud IAM policy.

All data is made up. The card-scope answers are a first pass for discussion, not an assessor's ruling, and the policy check is not a policy simulator.

## What you can do

- Move card entry to a payment provider's page, or separate a system from card systems, and see scope and risk change.
- Set the engineer-weeks available and get the work ranked by risk removed per week. Controls the platform cannot take are listed for an owner to decide.
- Change the control state of any stack to what engineering reports.
- Paste an IAM policy and get the statements that need narrowing.
- Copy a four-sentence board brief.

## Run

    pip install -e '.[dev]'
    pytest -q
    PYTHONPATH=src uvicorn stackcover.api:app --port 8080

Python 3.11, FastAPI, plain HTML and JavaScript, Docker.

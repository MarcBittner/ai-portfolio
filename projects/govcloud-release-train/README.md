# Release train: gates to a government region

One build moves from development to staging, commercial production and a government region. Each
step has gates, a failed gate offers its fix, and everything lands on a hash-chained change record.
All data is made up. No cloud account, cluster or pipeline is connected.

**Live demo: [govcloud-release-train.demo.tanglement.ai](https://govcloud-release-train.demo.tanglement.ai)**

## What a visitor can do
- Promote the release and read why it is refused.
- Apply a fix and watch the Helm values change.
- Try to approve their own change, then approve as a second person.
- Show the evidence pack, or edit a record on a copy and see the chain check fail.
- Follow a six step tour.

## Gates
Same image as staging tested, signature and SBOM, critical findings (in the government region also high ones
without a POA&M item), Flyway migrations in
order without a column drop, secrets by reference, model endpoint in a government region, cluster
equal to Git, and a second person's approval. Each names the NIST 800-53 control it relates to.

## Limits
The mapping to controls is written by hand and is not an audit opinion. Scan findings, the cluster
and the model endpoint are sample data, and a fix edits that data. The page keeps your actions in
memory and the server replays them: a reload starts over.

## Stack
Python 3.11, FastAPI, plain JavaScript. No model service and no keys.

## Run
```
pip install -e '.[dev]'
pytest
uvicorn releasetrain.api:app --app-dir src --port 8080
```

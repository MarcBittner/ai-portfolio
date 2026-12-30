# Autonomy model release gate

A team has a new perception model for its self-driving vehicles. Should it be released, and on which sites?
The page compares it with the shipped model slice by slice (site, lighting and weather, object type), checks
latency on the vehicle computer and false detections, and writes the release note.

The sites, vehicle computers, models and results are made up. No real company or system is connected.

**Live demo: [av-release-gate.demo.tanglement.ai](https://av-release-gate.demo.tanglement.ai)**

## Try it

1. Read the default result: two sites ship, the station route is held for one unproven cyclist slice.
2. Pick candidate C: the station route gets worse for cyclists and is held.
3. Pick candidate B with 32-bit float: every site is too slow. 16-bit fixes it.
4. Pick 8-bit integer: recall at night drops.
5. Paste your own counts and check them.

## How it works

- A slice passes only when the lower end of Newcombe's 95 percent interval for the change in recall is above the
  allowed drop. An unproven slice with pedestrians or cyclists holds the site; an unproven vehicle slice is listed
  to watch.
- The events still needed assume the observed rates stay the same.
- A rise in false detections holds a site when it is over the limit and unlikely to be chance.
- Limits: the two models' counts are treated as independent samples, which is cautious when both ran on the same
  events. Latency is a fixed made-up figure per model, scaled by computer and number format. Nothing is stored.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn releasegate.api:app --app-dir src --port 8080
```

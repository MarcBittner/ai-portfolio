# Care operations improvement pipeline

Takes a workflow someone watched in a care organisation from discovery to scale: what it could save,
which AI tools may touch its data, and whether the pilot earned a rollout.

All workflows, people and numbers are made up. Nothing typed is stored.

**Live demo: [care-ops-improvement-pipeline.demo.tanglement.ai](https://care-ops-improvement-pipeline.demo.tanglement.ai)**

## Try it

1. Press **Start the guided tour**.
2. Try to move **Shift handover summary** on before the privacy sign-off.
3. Raise the weekly users of the scheduling pilot and watch the verdict change.

## How it works

- Seven stages: Discover, Diagnose, Prioritize, Design, Pilot, Validate, Scale. Each names what must exist
  before an item leaves it (`core.missing`).
- Data class sets the tool rule. Passwords and keys block the item; staff and health data need a sign-off.
- Verdict: **stop** if errors rose or the gain is under half the target; **extend** if the target or 60% weekly
  use is missed; otherwise **scale**.
- The savings shares and hourly cost are planning assumptions, shown on the page. No model is called and no
  real system is connected. The data rules are illustrative, not legal advice.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn pipeline.api:app --app-dir src --port 8080
```

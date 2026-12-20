# aws-platform-options-desk

![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)

A desk for the decisions a lead cloud architect has to defend: where a new service should run, how teams get generative AI, how accounts are governed. For each one it lays out the context, the criteria and the options, scores them, and then does the part people skip: it tells you whether the answer survives a different opinion. It also keeps a technology radar where a new technology moves from assess to trial to adopt only when its gates are met.

**Live demo:** see the link in the application. All data is synthetic.

## Try it in three minutes

1. Open **Options analysis** and pick *Where should the new claims-adjudication API run?* The ranking, the reasons and a stability check appear. The self-managed option is crossed out: it fails the two-zone constraint, whatever it scores.
2. Drag the weight on *Operational load on the platform team* up and down. The ranking and the "smallest change that flips it" line update. Raise *Reuse across the three teams* and watch the winner change.
3. Press **Explain in plain words**. The label says whether a model or a template wrote it; a model's text is rejected if it states a number that code did not compute.
4. Read the **Decision record** below: context, constraints, weights, options, recommendation, and what would change it.
5. Pick *How should teams get generative AI on AWS?*: the public-API option is excluded because it fails the health-data constraint.
6. Open **Technology radar** and press *Try to advance* on each item. The managed agent runtime is blocked for three reasons; fill in an owner, a pilot scope and an exit criterion and it clears for trial. The private model endpoints are blocked until the security review reads *passed*.

## Why it is built this way

- Options analysis is context, criteria, options and a recommendation. Each part is a field, so none can be left out.
- A hard constraint is not a weight. An option that fails one is excluded, not penalised.
- A recommendation is only as good as the weights behind it, so the desk searches for the smallest weight change that flips it and says whether the call is stable.
- Code decides, the model narrates. Scores, ranking and gates are plain tested functions.
- Adopting a technology is a decision with gates, not a mood: owner, bounded pilot, exit criterion, evidence and a security review.

## Run it

```bash
cd projects/aws-platform-options-desk
pip install -e ".[dev]"
uvicorn optdesk.api:app --port 8040
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model summaries.

## Technical details

- Python 3.11, FastAPI, pydantic; one static page with no build step. Stateless: every request carries its weights.
- Score = sum of normalised weight x score (1 to 5) scaled to 100. Sensitivity moves one weight at a time in 1-point steps, rescaling the others in proportion, and reports the smallest shift that changes the winner; under 15 points is labelled sensitive.
- `POST /api/analyze` takes a built-in `decision_id` or your own `decision` JSON (criteria, options, scores 1-5, `knockouts`), plus optional `weights`.
- `POST /api/radar/advance` applies the stage gates to an item with optional field patches; nothing is stored.
- Container: `Dockerfile`, port from `$PORT`, `GET /health`.

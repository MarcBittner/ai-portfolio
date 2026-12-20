# toolchain-sre-estate-desk

A desk for the people who run a company's shared developer tools: the artifact registry, the code-quality scanner, source control and the developer portal. Hundreds of teams depend on them, so they need the same reliability discipline as a product.

The first screen shows who is actually on the paved road, then gives each of the four tools an SLO, an error budget and a burn-rate alert. An incident view walks a real-looking registry slowdown from page to mitigation and drafts the blameless postmortem. The last table is the modernization plan: migration waves that only start when the budget of the tool they lean on is healthy.

## Try it

1. Read the estate table: which business units are off the paved road.
2. In the SLO table the artifact registry has burned past its budget and is paging; the policy column says what that means for change.
3. Open the registry incident, then draft the postmortem.
4. Read the roadmap: wave 2 (consolidating registries) is gated on that same budget.

## Technical details

- Python 3.11, FastAPI, one static page. All data is deterministic seeded sample data (48 teams, 4 tools); no external calls.
- Burn-rate alerting uses the multi-window rule: page when the 1 h burn is at least 14.4x and the 6 h burn at least 6x; ticket when both are at least 1x.
- Endpoints: `/health`, `/api/estate`, `/api/slos`, `/api/incidents[/{id}[/postmortem]]`, `/api/roadmap`.
- `./run.sh setup|serve|test|lint`.

# platform-team-operating-model-desk

A desk for the lead of a developer-platform team that runs a company's shared tools: the artifact registry, the code-quality scanner, source control and the developer portal. Hundreds of teams depend on them, so they need product-grade reliability, and the platform team needs an operating model that keeps it that way.

The first screen shows who is actually on the paved road, then gives each of the four tools an SLO, an error budget and a burn-rate alert. The operating-model view turns those budgets into staffing: a squad whose budget is gone moves most of its people to reliability work and goes on call, and standards adoption shows where the platform is winning. An incident view walks a registry slowdown from page to mitigation and drafts the blameless postmortem. The last table is the modernization plan: migration waves that only start when the budget of the tool they lean on is healthy.

## Try it

1. Read the estate table: which business units are off the paved road.
2. In the SLO table the artifact registry has burned past its budget and is paging.
3. In the operating model, see that squad drop to 10% roadmap work while healthy squads keep 70%.
4. Open the registry incident, then draft the postmortem.
5. Read the roadmap: wave 2 (consolidating registries) is gated on that same budget.

## Technical details

- Python 3.11, FastAPI, one static page. All data is deterministic seeded sample data (48 teams, 4 tools, 14 engineers); no external calls.
- Burn-rate alerting uses the multi-window rule: page when the 1 h burn is at least 14.4x and the 6 h burn at least 6x; ticket when both are at least 1x.
- Capacity rule: budget exhausted gives 10% roadmap capacity, under 25% left 40%, otherwise 70%.
- Endpoints: `/health`, `/api/estate`, `/api/slos`, `/api/operating-model`, `/api/incidents[/{id}[/postmortem]]`, `/api/roadmap`.
- `./run.sh setup|serve|test|lint`.

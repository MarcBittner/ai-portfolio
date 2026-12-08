# arbiter


![arbiter](docs/screenshot.png)

An OpenAI-compatible proxy that finds where you overpay for model quality, and reroutes to cheaper or local models only when measured quality stays above a floor you set.

## Try this

1. Run the offline demo: observe, opportunities, route, report.
2. Run `./run.sh serve`, open the console and read the savings next to the measured quality retention.
3. Switch the mode between `observe`, `route` and `off`.

With `LLM_GATEWAY_URL` set, the simulation runs its live requests on the shared free-LLM gateway and the result note names the tier that answered. With only that one model reachable there is nothing to compare, so no quality is measured and nothing is rerouted; add a provider key or Ollama to see routing decisions.

## Architecture

- **Modes:** observe (shadow-judge only), route (apply measured rules), off (passthrough).
- Quality is measured by running candidate models and judging against the baseline, never estimated.
- Response caching and prompt-prefix caching as zero-quality-impact levers.
- **Python 3.11 + FastAPI** proxy with a web console.

## Run locally

```bash
cd projects/arbiter
./run.sh setup
./run.sh demo        # offline, no keys
./run.sh serve       # http://127.0.0.1:8030
./run.sh test
```

## Tests

pytest suite in `tests/`; run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).

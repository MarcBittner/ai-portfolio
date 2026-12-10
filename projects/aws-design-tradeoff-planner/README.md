# aws-design-tradeoff-planner

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![screen](docs/screenshot.png)

A client says what they need: traffic, uptime, how long they can be down, compliance, budget, team size. This tool puts two AWS designs side by side with the monthly cost of each, how each one fails, and what the extra money buys. When the asks cannot all be true at once, it says which one has to move.

**Live:** https://aws-design-tradeoff-planner.demo.tanglement.ai. All data is made up, and prices are rough planning figures, not a quote.

## Try it in three minutes

1. The **Customer support platform** brief is loaded. It needs to survive losing a region, so a two-region warm standby is recommended, next to the cheaper single-region design and the four checks that design fails.
2. Change **Must survive losing a whole region** or the availability target and watch the recommendation move.
3. Press **Small team, new product**. The answer drops to one region and a much smaller bill.
4. Press **A request to push back on**: five nines, zero data loss, PCI, a small budget and two engineers. The tool refuses to recommend and lists why, with the numbers.
5. Press **Explain it to an executive**. A language model writes two plain sentences. If it states a number that is not in the plan, its text is thrown away and the page says so.
6. Press **Run the labelled-brief eval**.

## Why it is built this way

- Code decides, the model words. Costs, checks, the recommendation and the pushback are plain tested functions, so the same brief always gets the same answer.
- Model output is checked, not trusted. When asked to fill gaps in a brief, a model value is kept only if that number is actually written there.
- Assumptions are visible. Every requirement is tagged stated, assumed, model or edited.
- Failure modes include the unglamorous one: replicas copy a deleted row, so only point-in-time restore helps.

## Technical details

- Python 3.11, FastAPI, one static page. No cloud account is touched.
- Four reference designs (serverless; ECS and Aurora in one region; warm standby with Aurora Global; active-active with EKS and DynamoDB global tables). The recommendation is the cheapest that passes availability, outage length, data loss, region survival, budget and team size.
- Cost lines use approximate us-east list prices and take average traffic as a quarter of peak. Availability and recovery times are planning assumptions written in `core.py`.
- The model is reached through a shared free gateway (`LLM_GATEWAY_URL`); without it the page still works and labels the text as a template.

```bash
pip install -e '.[dev]'
pytest -q
python -m aws_design_tradeoff_planner.evaluate
uvicorn aws_design_tradeoff_planner.api:app --port 8000
```

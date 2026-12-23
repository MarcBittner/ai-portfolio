# ai-workload-territory-planner

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ai-workload-territory-planner-demo.tanglement.dev

![territory screen with the quarter target and ranked account list](docs/screenshot.png)

For someone who sells AI and machine learning workloads on a data platform and has to hit a number every quarter. It ranks the accounts in a territory, shows how much new pipeline is still needed, plans a sales play for each account with a consumption estimate, and turns what customers say into a ranked list for the product team. All companies, people and figures are invented.

## Try it

1. Press **Reset sample data**. The top row shows the **Q1 target** of $420,000, pipeline at **1.57x** the gap against a goal of 3x, and **$509,700** of new pipeline to create.
2. Press **Meridian Mutual**. The document extraction play shows an estimate of $192,200 a year. Press **Move to Implementation**: it is refused, because the security review and Field CTO briefing are missing.
3. Tick **Security review passed** and **Field CTO briefed**, then press **Move to Implementation** again. The deal moves.
4. Press **Draft executive brief with AI**. A note to the sponsor appears, with a line saying whether a model or the standard template wrote it. It can take up to a minute.
5. Press **Customer needs**, choose **Keystone Credit Union** under **Account** and press **Read note**. Each sentence is sorted and blockers are marked. **Open product brief (Markdown)** gives the version to send to product.

## Why it is built this way

- Account score and pipeline totals are SQL views and queries, shown on screen, so a ranking can be questioned line by line.
- Stage gates are enforced by the API. A deal cannot move forward without the facts that stage needs.
- The estimate comes from volume, tokens and price per credit, all visible and editable. The pipeline value is that same number.
- A language model may write the executive note and code checks it: company named, figure exactly as calculated, no added amounts or promises. Otherwise the template is used.
- Customer needs are sorted by fixed rules, not a model, so every theme traces to a quoted sentence.

## Technical details

- Python 3.11, FastAPI (`/docs`), SQLite in memory, plain HTML and JavaScript.
- `schema.sql` holds the sample data and the account view. `plan.py` has coverage, fit, sizing and gates. `needs.py` sorts notes. `ai.py` drafts and checks the note.
- Data resets on restart and visitors share it.
- Tests: pytest for the rules and the API, run in CI.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Credit rates and token counts are planning assumptions, not a price list.
- Not included: sign-in, a CRM connection, more than one seller or territory.

```sh
docker build -t ai-workload-territory-planner . && docker run -p 8080:8080 ai-workload-territory-planner
```

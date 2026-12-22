# department-automation-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://department-automation-desk-demo.tanglement.dev

![ranked requests and an invoice pilot](docs/screenshot.png)

People, Finance, Operations and Recruiting all want something automated, and one person has to choose what to build and prove that it works. This desk ranks each team's request by what it saves against what it costs, then runs the built tools on a week's inbox while a person checks every result before rollout. The company and all of its data are invented.

## Try it

1. Press **Reset sample data**. Six requests are listed with hours a month, build days, payback and a decision. Invoice matching is first; rejecting applicants is left to people.
2. With **Match supplier invoices to purchase orders** selected, press **Run on this week's inbox**. Three invoices are ready to pay, one is held because the amount differs and one has no order number.
3. Press **Approve** on all five rows, then **Roll out to the team**. The hours saved total at the top goes up.
4. Under **New request from a team**, press **Use the example**, then **Assess request**. It joins the list as **Queue**, with a short build brief.
5. Select **Answer repeat policy questions** and press **Run on this week's inbox**. Three answers cite a handbook section. The gym question goes to the People team.

## Why it is built this way

- The order of the backlog is arithmetic anyone can check: hours saved, build days and months to pay back. A model never picks what gets built.
- A request that would decide about a person is never marked for build, however fast it would pay back.
- A tool is rolled out only after a person has checked every pilot item and agreed with at least 80% of them.
- A model reads free text and its answer is checked. A policy answer with a number that is not in the handbook is replaced by the handbook text. If the model is down, the rules still run and the screen says what was used.

## Technical details

- Python 3.11 and FastAPI, a JSON API (`/docs`) and one HTML page with plain JavaScript.
- Invoice matching and interview booking are rules only. Policy answers, unclear tickets and build briefs call a model through an OpenAI-compatible endpoint set in `LLM_GATEWAY_URL`.
- State is in memory. It resets on restart and visitors share it.
- Tests (pytest) cover the ranking, each of the four tools, the rollout gate and the rejection of an invented number.
- Not included: sign-in, real connections to payroll, ledger, ticket or calendar systems, saved history.

```sh
docker build -t department-automation-desk . && docker run -p 8080:8080 department-automation-desk
```

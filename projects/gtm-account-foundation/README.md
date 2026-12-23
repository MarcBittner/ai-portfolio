# gtm-account-foundation

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![data checks, the match queue and one row per account](docs/screenshot.png)

A software company that sells contact center tools keeps facts about each customer in its CRM, in bought intent and company data, in product usage logs and in billing. The names do not line up, a vendor can change a file overnight, and each team gets its own number. This demo joins them into one row per account, holds back what it cannot trust, and lets people ask questions in plain words. All data is invented.

## Try it

1. Press **Reset sample data**. Under **Vendor records that could not be joined safely**, three records wait. In the **Harbor Lending Group** row choose **Harbor Lending** and press **Confirm match**. Two are left.
2. Under **One row per account**, set **Show** to **At risk**. Each row shows adoption, the change in usage, ARR and the renewal date.
3. Open **Vendor load** and press **Deliver changed file**. It is quarantined with three reasons and the old data stays. **Deliver corrected file** loads.
4. Open **Ask the data** and press **ARR in the West**, then **What was revenue by region?** The first shows the number, its definition and the SQL. The second is refused. Press **Run answer test** for the score.
5. Open **Access and changes**. As **Marketing analyst**, email and phone read `masked`. With **You are** set to **Ana**, press **Approve** on her own request and it is blocked. Switch to **Ben** and it is approved. Both attempts appear under **Audit trail**.

## Why it is built this way

- A vendor record joins on website, or on exact name when it has no website. A wrong join is harder to find than a missing one, so near matches wait for a person.
- A question only chooses a metric, a grouping and filters from a fixed list. The code writes the SQL, so a language model cannot invent a column or a definition.
- Self-service is scored against hand-written SQL, and refusing counts as the right answer when the data cannot support one.
- The app and the Terraform file read the same list of roles and grants, so the two cannot drift apart.

## Technical details

- Python 3.11, FastAPI (`/docs` lists the API), DuckDB with the model written in SQL (`model.sql`), plain HTML and JavaScript.
- `terraform/main.tf` defines Snowflake roles and table grants from `access.json`. It is not applied to any account here.
- Questions are read by built-in rules. Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to have a model read them instead; its plan passes the same checks.
- Tests: pytest covers matching, the quarantine, refusals, rejected model plans, masking, self-approval and the audit hash chain.
- Data is held in memory, resets on restart and is shared by visitors.
- Not included: sign-in (the role and name pickers stand in for it), scheduled pipelines, a real warehouse.

```sh
docker build -t gtm-account-foundation . && docker run -p 8080:8080 gtm-account-foundation
```

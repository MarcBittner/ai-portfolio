# negotiated-rate-explorer

![explorer](docs/screenshot.png)

Hospitals and insurers publish what they have agreed to pay, but the files are huge and hard to read. This app answers the question people actually have: **what does each payer pay for the same procedure, and where?**

**Live:** https://negotiated-rate-explorer.demo.tanglement.ai. All providers, payers and rates are synthetic.

## Try it (about 3 minutes)

1. Open the page and select **How much does Crestline pay for a head CT in the South?** The question becomes filters you can see and change.
2. Read the chart: each bar is the middle half of one payer's rates and the dot is the median. The same numbers are in the table under it.
3. See **Crestline by provider** to find which providers drive the rate up.
4. Press **Summarize this comparison** for the answer in two or three sentences.
5. Change the procedure, region or plan type and watch the row counts and timing.

## Why it is built this way

- A range and a median say more than an average: one contract can be several times another.
- Published files contain placeholder values such as $0.01 or $999,999.99. They are removed before any statistic, and the page says how many were removed.
- The AI only does language: it reads the question and words the summary. A filter it proposes must use real catalog values that match the question, and a summary with a number the query did not produce is rejected. When the free model is busy or wrong, code answers and the page says so.

## Technical details

- **Go**, standard library only. 1.2 million rates are generated from a fixed seed at startup and held in columns in memory, indexed by billing code, in well under 100 MB.
- **Vue 3** front end and **Chart.js**, both vendored and embedded in the one binary; no front-end build step.
- API: `GET /api/meta`, `GET /api/compare?code=&region=&plan=`, `GET /api/providers?code=&payer=`, `POST /api/ask`, `POST /api/explain`, `GET /health`.
- Model calls go through the shared [llm-gateway](../llm-gateway) (`LLM_GATEWAY_URL`). Without it the app runs fully on the keyword reader and templates.
- Scale-up path, not built here: load rate files into Postgres or a columnar store partitioned by billing code and precompute the percentiles per payer and region.

```bash
./run.sh serve   # http://127.0.0.1:8080
./run.sh test    # gofmt, vet, tests with the race detector, question-reader eval
```

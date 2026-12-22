# leeway

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://leeway-demo.tanglement.dev

![autonomy map screen](docs/screenshot.png)

Before anyone builds an agent, someone has to say how much it may do alone, and prove it. Leeway reads past expert decisions and answers per kind of case: an AI rule may run alone; approve without review, no AI needed; suggest to a person; do not automate; or not enough data. On the data shown, no kind has earned an AI the right to run alone, and one needs no AI at all. It shows the rule, the later cases it was tested on and every error. It only ever approves. It never denies. The demo runs on real public medical review decisions from California.

## Try it

1. Read the first line: how many kinds have earned it, and which is nearest. Then put your own minutes and hourly cost in.
2. Open **Weight-loss drugs**. Read the rule and every case it got wrong.
3. Press **Test “approve every case”**. It is right 92 % of the time and the gate still blocks it.
4. Under **Ask the expert**, use the example answer. One condition is proposed, replayed on later cases, and waits for you.
5. Under **Take away**, try to make `check_case` deny.
6. Or press **3-minute tour**, or **Your file** to run your own CSV. You say what each decision value means before anything is scored.

## Why it is built this way

- The rule finder is handed a file with no test rows in it. The target was written down before any result.
- A floor, not an average: 9 of 10 right on 10 cases earns nothing.
- A rule must beat approving everything, or it has learned nothing.
- The reviews were written by people who knew the outcome, so the sentences that judge are cut out, the leak is measured, and the limit is stated on screen.

## Technical details

- Python, FastAPI, DuckDB, scikit-learn; React and TypeScript.
- LangGraph holds the ask, propose, replay, approve loop with a real pause. LangChain makes the one live Claude call. LlamaIndex with a Hugging Face embedding model finds look-alike cases decided differently. An MCP server at `/mcp/` offers `list_case_types`, `get_rule` and `check_case`.
- Bedrock and Vertex are a setting, untested.
- Data: [California DMHC independent medical review determinations](https://data.chhs.ca.gov/dataset/independent-medical-review-imr-determinations-trend), downloaded at image build with a checksum and not republished here. Second set: New York external appeals from [Persius/hicric](https://huggingface.co/datasets/Persius/hicric). The warranty example is generated.
- Tests: pytest on the logic, the API and the real public file, Vitest for the page, Playwright for the tour.
- Docs: [architecture](docs/ARCHITECTURE.md), [evaluation](docs/EVALUATION.md), [run it on yours](docs/RUN-ON-YOURS.md), [runbook](docs/RUNBOOK.md), [one page](docs/EXEC-ONE-PAGE.md).

```sh
docker build -t leeway . && docker run -p 8080:8080 leeway
```

# net-new-pursuit-review

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![pipeline table with a verdict per account](docs/screenshot.png)

A pre-sales manager whose engineers chase brand-new accounts has to decide where their weeks go. This desk says which deals are backed by evidence, holds back proofs of concept that have no agreed finish line, and shows what each engineer should ask next. All accounts, people and figures are invented.

## Try it

1. Press **Reset sample data**. **Rep commit** reads $5,700,000 and **Commit backed by evidence** reads $3,900,000. The difference is **Northgate Retail**, marked **Walk away**.
2. Press **Calder Health System**, then **Start proof of concept**. It is blocked: it has only one success criterion.
3. Fill **Success criterion** and **Target**, tick **Buyer agreed**, press **Add criterion**, then **Start proof of concept**. It now reads running.
4. Press **Tessel Motors**. Pick **Economic buyer** under **Item**, type a note and press **Record evidence**. Do the same for **Decision criteria**, **Decision process** and **Paper process**. The verdict moves from **Close the gaps** to **Pursue**.
5. Press **Northgate Retail**, then **Draft call plan with AI**. Under **Displacement cost over five years**, set **Usable TB** to 100 and watch the payback time drop from 26 to 10 months.

## Why it is built this way

- A score only counts with a note saying what the buyer said or did, so a hopeful rep call cannot raise it.
- A high total is not enough to pursue: pain, champion, economic buyer and metrics must each have evidence.
- The proof of concept gate is enforced by the server: two or more criteria with targets the buyer agreed to, a named buyer, a champion and an end date within six weeks.
- A language model may draft the call plan, and code checks it has a question for every gap and no invented figures. Otherwise the standard questions are shown, and the screen says which one you are reading.

## Technical details

- Python 3.11 and FastAPI (API docs at `/docs`), with one plain HTML and JavaScript page.
- Scoring, the gate and the cost model are plain functions in `src/pursuit/rules.py`.
- Cost model: support, hardware price, power at $0.14 per kWh and admin time at $95 an hour.
- Tests cover verdicts, the gate, the evidence rule, payback and the draft check.
- Data lives in memory, is shared by all visitors and resets on restart.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the standard questions are used.
- Not included: sign-in, a CRM connection, stored history.

```sh
docker build -t net-new-pursuit-review . && docker run -p 8080:8080 net-new-pursuit-review
```

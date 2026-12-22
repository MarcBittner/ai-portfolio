# ai-capability-pathway-planner

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ai-capability-pathway-planner-demo.tanglement.dev

![pathway blueprint screen](docs/screenshot.png)

Someone who sells AI training to employers has to turn loose interview notes into an offer: who needs which skill, at what level, what the catalog already teaches and what has to be built. This planner does that, then shows which existing courses change how people work and what to do next. The employers, courses and figures are all invented.

## Try it

1. On **1. Employer discovery**, keep **Brightwater Health** and press **Find capability needs**. It can take up to 45 seconds. The blueprint opens with six needs, each quoting its note.
2. Press **Approve blueprint**. It is refused, with a list of gaps to decide and success measures to add.
3. Press **Fill suggested decisions and measures**, then **Approve blueprint**. A pathway appears, by workforce group across Foundational, Applied and Specialized.
4. Open **3. Evidence and roadmap**. Each course has a Keep, Improve or Retire call from the share of learners using it on the job.
5. Under the roadmap, move **Differentiation** to 5. **Develop: Supervising AI agents** moves from fourth to second.

## Why it is built this way

- Every need carries the sentence it came from, so a reader can check it. A model cannot supply its own quote.
- Keyword rules read every note and a small language model reads them again. Where they pick a different skill, a person chooses. If no model answers, the planner still works and says so.
- Coverage, approval, course calls and roadmap scores are plain code with stated rules, so anyone can dispute a number.
- Courses are judged by use on the job, not completion. A course most people finish but few use is marked Improve.

## Technical details

- Python 3.11 and FastAPI (`/docs`), one static page in plain JavaScript. No database: the data is fixed and your edits stay in the browser.
- `src/pathways`: `discovery.py` reads notes, `planning.py` holds the rules, `data.py` the invented data.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it only the rules read.
- Tests (pytest, run in CI) cover reading, model output checks, the approval gate, course calls and roadmap ranking.
- Not included: sign-in, saved blueprints, real learner data.

```sh
docker build -t pathway-planner . && docker run -p 8080:8080 pathway-planner
```

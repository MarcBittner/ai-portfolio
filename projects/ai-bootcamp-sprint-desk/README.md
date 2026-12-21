# ai-bootcamp-sprint-desk

Running a four-month AI-engineering program for working developers means three jobs every sprint. Before it starts, each lesson has to fit a 90-minute class and its code has to run on today's models and libraries. During it, the instructor runs live code demos. Afterwards, the sprint projects of several four- or five-person teams have to be graded, and the people falling behind found early. This desk does all three on invented content.

**Live:** see the link in the repository's project list.

## Try this (about three minutes)

1. **Sprint review.** The "RAGs, Agents & Workflows" sprint shows each lesson's minutes against the 90-minute limit. The agents lesson is 115 minutes, and its code uses a removed OpenAI call, a retired model and a legacy LangChain chain. Press **Apply fixes**: the old lines are replaced and the lesson turns ready. The over-long lesson stays flagged, because trimming a lesson is the instructor's decision.
2. **Live demo.** Press **Run demo**. A small BM25 search ranks six notes for the question and reports mean reciprocal rank (MRR) on a five-question set. Change the question and run again.
3. **Teams.** Three teams of four or five fellows have submitted the sprint project: write `tokenize` and `score` so a search ranks documents well. Each submission runs in a separate Python process with a 3-second limit against five checks, and a rubric judge reads the write-up. One fellow has not submitted, one has an infinite loop, one forgot to lowercase.
4. **Help someone catch up.** Open the fellow with no submission, paste a working `tokenize` and `score` (copy from a fellow who passes), add a write-up that names MRR, a baseline and a limitation, and press **Submit and regrade**. The team's "behind" count drops.

## What it shows

- **Preparing lessons** with a time budget and a check that code still runs on current APIs, with the fix proposed next to each finding.
- **Live code demos** that are real: retrieval, ranking and an evaluation metric, not a slide.
- **Grading that scales to a cohort.** Unit-style checks plus a judge with a written rubric, so a fellow sees which check failed and why.
- **Finding people who fall behind** from results rather than from who asks.

## Run it locally

```bash
cd projects/ai-bootcamp-sprint-desk
pip install -e ".[dev]"
ruff check src tests && pytest -q
PYTHONPATH=src uvicorn sprint_desk.api:app --port 8080
```

## Technical details

- FastAPI, Pydantic, pytest and ruff; no database and no model calls. State lives in memory and resets on restart.
- `review.py` holds the minute budget and the drift rules (pattern, reason, replacement). `demo.py` is BM25 with k1 1.5 and b 0.75, and MRR. `grader.py` runs each submission with `python -I` in a subprocess and a timeout, and applies a keyword rubric. The rubric judge is a stand-in for an LLM judge; the rubric shape (criterion, met, score) is the same.
- Submissions run on the server as untrusted code in a subprocess with a timeout only. Do not host this with real learners' code without a container sandbox.

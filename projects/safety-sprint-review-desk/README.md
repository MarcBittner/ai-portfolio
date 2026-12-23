# safety-sprint-review-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://safety-sprint-review-desk-demo.tanglement.dev

![end-of-sprint review screen](docs/screenshot.png)

A program that runs research sprints in AI safety ends each round with more than a hundred projects. Each person who submits should get useful feedback and a fair rating, but some reviewers score harder than others. This desk corrects for that, drafts the feedback, points out strong people who were overlooked at intake, and checks whether a change to the program helped. All people, projects and numbers are invented.

## Try it

1. Open the page and press **Raw average**. The second card counts 11 strong yes. Press **Adjusted for strictness** and it counts 14.
2. Press **Missed at intake**, then **Participant 051**. You see both reviewers' scores, how strict each one is, and the feedback to send.
3. Under **Add your review**, set all four scores to 1 and press **Add review**. The rating drops to *Yes* and the feedback is marked **HOLD** because reviewers disagree.
4. Press **Did the change help?**. *Explains why it matters* went up. The share of strong yes is *Too close to call*.
5. Press **Open problems**. Under *Sandbagging on capability evals*, type a **First experiment** and press **Save problem**. It changes to *Ready for newcomers*.

**Reset sample data** puts everything back.

## Why it is built this way

- Strictness is fitted from shared work: six projects scored by everyone and two reviewers on each other project. A plain average would reward whoever drew the generous reviewer.
- A wide gap between reviewers holds the feedback instead of averaging the disagreement away.
- Feedback is assembled from the scores and reviewer notes by fixed rules, so every line can be traced and no one gets invented praise.
- A round comparison shows an interval and says *Too close to call* when the interval includes zero, so a small sample is not reported as progress.

## Technical details

- Python 3.11 and FastAPI (API reference at `/docs`), with one static page in plain JavaScript.
- `scoring.py` holds the strictness fit, rating bands, feedback text and 95% intervals as pure functions. `data.py` generates the two sample rounds from a fixed seed.
- Data is held in memory, shared by all visitors, and reset on restart. Your own review counts as given, because one review is not enough to judge strictness.
- Tests cover the fit, bands, verdicts, the review and problem endpoints and input limits.
- Not included: sign-in, a database, sending messages, a language model.

```sh
docker build -t safety-sprint-review-desk . && docker run -p 8080:8080 safety-sprint-review-desk
```

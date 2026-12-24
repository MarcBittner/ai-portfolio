# systems-code-verification-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://systems-code-verification-desk-demo.tanglement.dev

![a Go answer that passes its unit test and fails the race detector, beside the corrected solution](docs/screenshot.png)

People who build training and test data for code models have to say whether a model's answer is right, and why. Code that passes its unit tests can still race, read freed memory, leak or slow to a crawl. This demo lets you judge such answers, then runs deeper checks to see if you were right, and saves each judgement with its correction as a dataset record. The tasks and answers are invented. The answers were written for the demo to look like model output; no model produced them.

## Try it

1. The page opens on **Per-key hit counter**. Press **Run unit tests**. The answer shows **PASS**.
2. Press **Reject**, choose **Data race** under **Error category**, type `Count reads the map without the lock while Inc writes it.` in **Rationale**, and press **Run full verification**. The verifier says **Reject**: the race detector fails the answer and passes the corrected solution.
3. Press **Add to dataset**.
4. Press **Scoreboard**, then **Run all tasks**. It reads **6 of 7 answers that pass their unit tests are wrong**. The seventh, **Lazy config load**, is correct and should be accepted.
5. Press **Dataset (1)**, then **Download JSONL**. You get one record with the prompt, the answer, the correction, your rationale and the evidence.

## Why it is built this way

- **The reviewer goes first.** The result stays hidden until you give a verdict, a category and a reason, so the record holds your judgement and not a copy of the tool's.
- **Every check is run on the correction too.** A check that fails the fix, or cannot start, produces no record. This tests the verifier as well as the answer.
- **One answer is right.** A reviewer who rejects everything would look good on a set with only bad answers.
- **Built once, run many times.** Go and C++ are compiled when the image is built, so each check runs the real instrumented binary in well under the time a compile would take.

## Technical details

- **Stack:** Python 3.11 and FastAPI (`/docs`), React 18 built with Vite, Go 1.24, C++17 with GCC 14, Node 20.
- **Checks:** `go test -race`, AddressSanitizer with UndefinedBehaviorSanitizer on seeded random input, a goroutine count after failed calls, 100 concurrent callers in JavaScript, and a comparison count budget in Python.
- **Layout:** `tasks/` holds each prompt, answer, correction and check. `src/codeverify/` builds them, runs them with a timeout and serves the page. Results are reused for ten minutes.
- **Tests:** pytest asserts that each bad answer passes its unit tests and fails the deeper check, that every correction passes, and the API rules.
- **Not included:** Rust and Java tasks, running code a visitor types, and sign-in. The dataset lives in the browser tab and is gone on reload.

```sh
docker build -t systems-code-verification-desk . && docker run -p 8080:8080 systems-code-verification-desk
```

# coding-benchmark-release-audit

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://coding-benchmark-release-audit-demo.tanglement.dev

![main screen](docs/screenshot.png)

A coding benchmark gives AI agents real programming tasks and ranks them by how many they solve. The ranking is wrong when the benchmark itself is wrong: a test that fails correct work, a test that lets wrong work pass, or an answer the agent could look up. This demo is for the person who has to publish such a ranking. It finds the tasks that cannot be trusted, lets you repair them, grades the stored work again and shows how the ranking changes. The agents, tasks and runs are invented.

## Try it

1. Press **Reset sample data**. Marten leads with 79%, and the heading says **Do not publish**. Press **Publish release**: it is refused, with the four tasks that block it.
2. In **Read durations with more than one unit**, a hidden test demands an error message the issue never mentions. Press **Drop test_rejects_garbage**. It is not applied, because a patch known to be wrong would then pass.
3. Press **Loosen test_rejects_garbage**. 12 stored patches are graded again and 6 verdicts change. Heron rises from 67% to 83%.
4. Open **Remove repeated tags** and press **Loosen test_each_tag_once**. Open **Split a row that has quoted cells** and press **Add test_doubled_quotes**: all four of Marten's passes turn into failures. Open **Compare version numbers** and press **Seal the repository history**: its 12 runs become void.
5. Press **Publish release**. Heron is now first with 95% and Marten has 70%, but the release must call it a tie, because five tasks are too few to prove a lead.

## Why it is built this way

- **Defects are found by running code.** Every task has two correct patches and at least two wrong ones, including the original code. A grader must accept the correct ones, reject the wrong ones and say the same in five repeats. A repair that breaks this rule is refused.
- **Changing a test is not the same as changing the task.** After a test change the stored patches can be graded again. After a change to the issue text or the repository they cannot, because the agents worked with the old one. Those runs are void and the task leaves the score for every agent.
- **The task is the unit of evidence, not the run.** Four runs on one task are not four independent facts. The claim uses an exact paired test over tasks, so more runs on the same tasks do not make a lead look proven.
- **A model may give an opinion, code checks it.** **Is this in the issue?** asks a language model whether the issue requires what a test checks. If its quote is not in the named line, the answer is thrown away and a plain text rule answers. The screen says which one you are reading. The opinion never changes a score.

## Technical details

- Python 3.11 and FastAPI (`/docs`), one HTML page with plain JavaScript, no build step.
- Tasks, patches and tests are ordinary files in `src/releaseaudit/bench/`. Each patch is graded in a new Python process with a time limit of 5 seconds. The hash seed changes between repeats, which exposes tests that depend on the order of a set.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint, `LLM_MODEL` names a model if the endpoint needs one. Without a gateway, or when it fails, the text rule answers.
- Tests cover each defect, refused repairs, regrading, void runs, the publish gate, the paired test, rejected model answers and gateway failures.
- Decisions live in memory. Visitors share them, and a restart clears them.
- Not included: running real agents, so void runs cannot be repeated here; writing your own test or patch, because the app does not execute visitors' code; sign-in. The agents' command logs are written by hand. A separate process is not a sandbox for hostile code. Finding a defect depends on having good correct and wrong patches, and people must write those.

```sh
docker build -t coding-benchmark-release-audit . && docker run -p 8080:8080 coding-benchmark-release-audit
```

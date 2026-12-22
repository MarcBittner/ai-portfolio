# coding-task-verifier-bench

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://coding-task-verifier-bench-demo.tanglement.dev

![a task whose example tests accept two wrong solutions](docs/screenshot.png)

A coding task used to train or test an AI model is only as good as the program that grades it. If the grader accepts a shortcut, the model learns the shortcut. If it rejects a correct answer, the model is punished for being right. This demo takes four small coding tasks, runs several solutions through each grader, and says whether the task is ready to submit. All tasks, code and data are invented.

## Try it

1. The page opens on **Renamed users keep their old name** with **Audit example tests** pressed. It says **Do not submit**: the example tests accept a fix that forgets deletes and one that removes the cache.
2. Press **Audit hardened verifier**. It says **Ready to submit**: both correct fixes pass, both wrong ones fail, and each row shows the reason.
3. Click **Incomplete: forgets delete** to load it under **Try your own solution**, then press **Run hardened verifier**. It is rejected with the step where stale data came back. Edit the code and run it again.
4. Press **Run jobs by priority**, then **Audit hardened verifier**. It says **Do not submit**: the statement is ambiguous, because two correct solutions disagree on equal priorities.
5. Tick **Add the tie rule to the statement**. The task is now **Ready to submit**, and the solution that breaks ties by id is rejected.

## Why it is built this way

- A verifier checks behaviour, not code. Two different correct solutions ship with each task, so a grader that only matches the reference answer is caught.
- Wrong solutions are part of the task. Incomplete, shortcut and hard-coded answers must fail before the task counts as ready.
- Speed is checked by counting comparisons and hashes, not by timing. A slow machine gives the same verdict as a fast one.
- Random inputs come from a fixed seed, and every audit runs three times. A verdict that changes between runs blocks the task.

## Technical details

- Python 3.11 and FastAPI (`/docs`). One plain HTML page, no build step.
- Each task is a small repository, a statement, several solutions and two verifiers: the example tests and a hardened one.
- Every verification runs in a new process with CPU, memory and time limits. A submitted solution gets a short list of built-ins and six standard library modules.
- Those limits suit a demo in a throwaway container. They are not a sandbox for hostile code on a machine that matters; real task environments would use a container or virtual machine per run.
- Comparison counting can be fooled by a solution that copies the keys into plain strings first. A production task would add a generous wall time limit.
- Tests: pytest covers each verifier on two seeds, the ambiguity flag, blocked escapes, endless loops and the API.
- `python -m taskbench audit` prints the hardened audit of every task and exits 1 if one is not ready.
- Not included: calling a model, saving submissions, accounts.

```sh
docker build -t coding-task-verifier-bench . && docker run -p 8080:8080 coding-task-verifier-bench
```

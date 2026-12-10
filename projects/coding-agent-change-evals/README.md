# coding-agent-change-evals

![A proposed change blocked because two kinds of work got worse](docs/screenshot.png)

When many engineers share one coding-agent setup, a small edit to it reaches everyone: a shorter rules file, a bigger context budget, a guardrail someone found annoying. This page tests such a change on 12 repeatable repository tasks, before and after, and says **ship**, **hold** or **block**.

**Live:** https://coding-agent-change-evals.demo.tanglement.ai (fictional repository, no sign-in)

## Try this (about three minutes)

1. The page opens on **Trim AGENTS.md to save tokens**. It saves tokens and is **blocked**: data migrations and house conventions got much worse, which the average alone would understate.
2. Click a task that dropped. Side by side you see what was in context, the tool calls, the patch and the hidden tests.
3. **Load rules by path and run tests before done** is **shipped**: more tasks pass, no kind of work gets worse. It also costs more tokens, and the page says so.
4. **Remove the protected-path hook** is **blocked** because the agent starts editing the CI file to get a green check.
5. **Raise the context budget a little** is **held**: the pass rate went up, but five runs per task cannot tell that apart from luck.
6. **Ask the model** to fix a function with and without the team rule. **Check the gate** to see how often it raises a false alarm when nothing changed.

## Why it is built this way

- An average hides damage, so each kind of work is judged on its own and any new guardrail breach blocks.
- "It went up" is not evidence. A change ships only if the whole 95% range is above zero, or quality holds and tokens drop by 15%.
- The gate is tested too, by comparing a setup with itself.

## What is real and what is simulated

Context selection under a token budget, the protected-path guard, the grader, the paired statistics and the gate are real code. The agent behind the four proposed changes is scripted: its chance of writing the right patch depends on whether the rule and the nearby code reached its context. That makes the numbers reproducible; they show how the measurement works, not how any particular model performs. Step 3 of the page uses a real model.

## Run it

```bash
pip install -e ".[dev]"
uvicorn change_evals.api:app --port 8080 --app-dir src
pytest -q
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to enable the live model.

## Technical details

| Piece | File |
|---|---|
| Tasks, hidden tests, rules file sections | `src/change_evals/tasks.py` |
| Context budget, tool trace, grader | `src/change_evals/harness.py` |
| Paired comparison, per-class intervals, verdict, A/A check | `src/change_evals/compare.py` |
| Restricted interpreter for model patches (no `eval`) | `src/change_evals/safe.py` |
| Live model client | `src/change_evals/llm.py` |

- Runs are paired by seed: both setups face the same random draws, so a difference comes from the setup.
- Intervals are normal-approximation 95% intervals on per-run pass differences. Tasks are treated as fixed: the result is about this task set, not all possible work.
- A class blocks when it drops more than 10 points and its interval excludes zero.
- Python 3.11, FastAPI, one static page, no database.

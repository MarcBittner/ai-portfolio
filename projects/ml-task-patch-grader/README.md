# ml-task-patch-grader

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ml-task-patch-grader-demo.tanglement.dev

![grader screen showing a rejected loss function](docs/screenshot.png)

A fix for a machine learning bug can look right and still be wrong. It can stop a crash but change the numbers, or run faster but produce different output. This demo takes four common PyTorch problems, runs each proposed patch, and accepts it only when measured results meet a written requirement. All data and model weights are generated and invented.

## Try it

1. Under **Loss turns into NaN**, press **Run checks**. The original code gets **REJECT**, and the line under the table says `log produced the first infinity`.
2. Press **Patch A: add 1e-8 inside the log**, then **Run checks**. The loss is now finite but far from the float64 reference, so it is still rejected. **Patch C: use log_softmax** gets **ACCEPT**.
3. Press **Inference is too slow**, then **Patch A: cache keys and values**, then **Run checks**. It is much faster, but the generated tokens differ from the reference almost at once.
4. Press **Training runs out of memory**, then **Grade all four versions**. Only **Patch C** lowers peak memory and keeps every gradient the same.
5. Change **Residual blocks** or **Tokens to generate** and run again. The measured values change with the size of the problem.

## Why it is built this way

- Every verdict comes from running the code. Each task compares against a reference: float64 cross entropy, uncached decoding, or a plain training step.
- Each task includes patches that fix the symptom and break something else. A grader that accepts them would be useless, so the tests assert that each one is rejected.
- Memory is read from the C allocator after every PyTorch op and backward node, not estimated from tensor shapes. This needs Linux with glibc.
- Checkpointing and SGD are a few lines of their own code, because the library versions load about 70 MB of modules that do not fit the memory budget.
- Visitors choose among patches that ship with the app. It does not execute code that a visitor types.

## Technical details

- Python 3.11, PyTorch (CPU, one thread), FastAPI (`/docs`), one static HTML page.
- Each task lives in `src/patchgrader/tasks/` with its patches and checks. The page shows the real source of the function it runs.
- The first NaN or infinity is located with a `TorchFunctionMode` that watches every op.
- The same grader runs from the command line: `python -m patchgrader kv-cache`.
- Tests: pytest grades every version of every task and checks the reason for key rejections.
- Not included: GPU or mixed-precision behaviour, user-submitted patches, stored results. Throughput depends on the machine; the requirement is a ratio against the reference measured in the same run.
- A logit scale near 1 does not trigger the NaN bug, so the original code passes there.

```sh
docker build -t ml-task-patch-grader . && docker run -p 8080:8080 ml-task-patch-grader
```

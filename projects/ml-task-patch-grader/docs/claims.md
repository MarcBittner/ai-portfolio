# Claims

Paths are inside this project. "Run copy" is a copy of the project installed with `pip install -e ".[dev]"` on Python 3.13.

- "A verdict comes from running the patch and measuring it." | src/patchgrader/grader.py:45 | live: ran the checks on three tasks, each row showed a measured value
- "At the default settings, one version of each task is accepted." | tests/test_grader.py:19 | ran pytest (22 passed) and graded all versions live
- "The other versions include fixes that hide the symptom and break something else, and tests expect each to be rejected." | tests/test_grader.py:20 | live: the 1e-8 patch gave a finite but wrong loss; pytest passed
- "The limit: with the logit scale set to 1 the NaN bug does not show, and the original code passes." | src/patchgrader/tasks/nan_loss.py:28 | run copy: graded at scale 1, all four accepted
- "Memory is measured from the C allocator, not estimated from tensor shapes." | src/patchgrader/tasks/activation_memory.py:96 | read the meter; run copy graded the memory task at 16 and 64 blocks
- "Visitors pick from patches that ship with the app." | src/patchgrader/api.py:13 | read the request model and the lookup; no field takes code
- "Patch C passes. The others use too much memory or change the gradients." | src/patchgrader/tasks/activation_memory.py:147 | live: original failed on memory, A on missing gradients, B on gradient match
- "Needs Python 3.11 or newer on Linux with glibc 2.33 or newer." | src/patchgrader/tasks/activation_memory.py:87 | read the code: it loads mallinfo2, added in glibc 2.33; ran on glibc 2.39

## Not run

- Docker build: no Docker here.
- The `export` line: the run copy installed PyTorch from the default index. The CPU index address answered 200.

## Pictures

Pending: a script adds main.webp and after.webp.

## Unsure

Nothing.

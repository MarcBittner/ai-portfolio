# Claims

- "The model proposes and the replay judges." | src/kpool/advisor.py:26 | pytest test_parse_and_judge; Eval gate 9 of 9
- "A reply must give the three settings as name=number, and other text around them is ignored." | src/kpool/advisor.py:19 | pytest: "use more nodes" parses to None
- "The comparison policy comes from a search." | src/kpool/sim.py:114 | pytest test_optimum_is_cheapest_feasible_over_grid
- "The code replays 240 policies per workload." | src/kpool/advisor.py:43 | grid sizes 8, 6 and 5
- "No model means no verdict on a model." | src/kpool/api.py:61 | local run without a gateway: note plus the code search result
- "The kernel has limits, not walls." | src/kpool/kernel_child.py:14 | ran the six sample cells through the pool: oom, refused, refused, timeout
- "It is not a security boundary: a cell can get round the hook, read environment variables and delete files." | src/kpool/kernel_child.py:23 | ran cells: read an environment variable and removed a file outside scratch; a second reader opened a listening socket and started a process
- "The second cell prints 42, because the kernel kept its state." | src/kpool/api.py:20 | ran both cells: 42
- "Set **Idle timeout (min)** to 2 and press **Replay these settings**." | src/kpool/sim.py:23 | replay of (2, 0, 4096): $25.69 against $75.27, fails on starts and lost state
- "Scores the best policy for three workloads and nine labelled proposals" | src/kpool/evaluation.py:7 | evaluate() passed with 9 gate rows
- "The pool holds 5 and refuses the next." | src/kpool/api.py:16 | read the default and the PoolFull branch
- "Each gets 256 MB of address space, a 3 second wait for a cell's reply and a 1 MB file-size limit." | src/kpool/kernels.py:76 | oom and timeout seen in the pool run

## Not run
- `pip install -e '.[dev]'` was run as `uv pip install` into a fresh environment.
- A connected model gateway was not tried.

## Pictures
pending. There is no public demo, so they need a local run.

## Unsure
none

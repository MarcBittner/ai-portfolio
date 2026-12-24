# Claims in the README and what was run

- "200 generated cases carry the answers of the Argo CD 3.6.7 and Kubernetes libraries, and the tests must agree with all of them." | tests/test_merge.py:77 | `pytest -q`. The Go program was run again and gave the same file byte for byte. The version is in tests/oracle/go.mod
- "The limit: they cover four kinds of object, client-side apply only." | tests/oracle/make_cases.py:79 | read the generator: Deployment, ConfigMap, Application, Service
- "The verdict reads **This fix lasts** 2 h 51 min." | tests/test_sim.py:113 | by hand: the freeze ends at 06:00, 10080 s after 03:12, Argo CD looks again 180 s later, the restart was at 10 s: 10250 s is 2 h 51 min. Read on the page in the container
- "The usual trick fails: at 03:12:05 the parent app `prod-root` switches auto-sync on again." | tests/test_sim.py:14 | by hand: pause at 0 s, self-heal after 5 s. Read in the log on the page
- "The autoscaler takes 14 workers back to 8, and no order of steps helps." | tests/test_sim.py:100 | `pytest -q`, and walked in the container
- "**Refresh the library cases:** in `tests/oracle`, run `python make_cases.py 220 1 | go run . > cases.json`." | tests/oracle/main.go:75 | run once: 220 cases go in, the program stops at 200 usable ones

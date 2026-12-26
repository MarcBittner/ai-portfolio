# Where each strong sentence comes from

- "To let all pods pass when the signature checker is down saves 2.5 days, but then whoever stops the checker can run any image." | tests/test_desk.py:69 | pytest: the advice takes 7 days, with that kind allowed 4.5
- "`tests/cluster_check.py` applies the sample to a throwaway Kubernetes 1.31 cluster." | tests/cluster_check.py:64 | run by hand on k3s v1.31.5: "pods are created for the same 4 of 15 workloads as in the app", changed files accepted, pod created 44 s after a blocked start, 41 s predicted
- "It created pods for the same 4 of 15 services as the app says, and accepted the changed files." | tests/cluster_check.py:66 | same run
- "All 15 services come back in 6.7 minutes." | tests/test_desk.py:38 | pytest, and the page after Use the advised changes
- "A platform team runs the registry, service discovery, routing and egress that all other services stand on." | src/coldstart/samples/platform.yaml:1 | description of the sample, read

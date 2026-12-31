# Demo

Someone broke into one container of a made-up web shop on Kubernetes. The page shows how far they get towards the customer database, the settings line that allows each step, and the one-line change that stops them.

- Live demo: https://container-break-in-path.demo.tanglement.ai
- Code: https://github.com/MarcBittner/ai-portfolio/tree/main/projects/container-break-in-path
- Repo path: projects/container-break-in-path

JD stack: Kubernetes (RBAC, service accounts, network policies), AWS IAM roles for service accounts, attack path and cloud identity analysis, Python
Demo stack: Python 3.11, FastAPI, Kubernetes YAML, AWS IAM JSON, vanilla JS page, pytest against a real kube-apiserver 1.36, Docker
JD problem: finding how a weakness in one container leads through cloud identity and permissions to data, and fixing it without stopping the workloads
Demo addresses: attack path and identity analysis on a small made-up cluster with one AWS role: each step tied to a file line and a public page, a one-line change tried on a copy and checked against seven accesses the shop needs; it does not cover CrowdStrike Falcon, Azure, GCP, a real cluster's traffic, container escape or CIS benchmark reporting

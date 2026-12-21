# cross-repo-agent-fleet

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)

![page](docs/screenshot.png)

A B2B platform for the materials industry is several applications on one cloud backbone: a Python SDK, a FastAPI service, a React/TypeScript front end and the infrastructure that runs them. One product change (here, a supplier lot number on every order) has to land in all four, correctly, at the same time. This demo does that with a fleet of agents: it splits the change into tasks that own different files, runs one agent per task in its own git worktree, has three reviewers try to refute the result, reconciles the branches, and only then moves `main`. A second panel stands up a new region for a tenant, migrates its data across regions and proves each step by reading it back.

**Live:** https://cross-repo-agent-fleet-demo.tanglement.ai · everything is synthetic; the four repositories are created fresh for every run and deleted after it.

## Try this (about three minutes)

1. **Run the fleet.** Four agents run at the same time, each on its own branch (`task/sdk`, `task/api`, `task/web`, `task/infra`). Their first pass has three realistic mistakes. Every agent's own check is green. The three reviewers find one each: an unscoped query that lets one tenant read another's lot, a NOT NULL column that would rewrite every existing order, and a web type that says the lot is never empty when the SDK says it can be. The agents rework, the reviewers re-read and cannot refute, and the merged tree passes four per-repo checks and four cross-repo probes before `main` moves.
2. **Turn the reviewers off.** The checks inside each repository stay green and the merge reaches the gates. The cross-repo probes hold it: an old order without a lot comes back as an empty string, and tenant `a` finds tenant `b`'s lot. `main` is untouched.
3. **Split it badly.** Two tasks that both own the same SDK file are refused before any agent starts. Press the next button to fan out anyway and watch git stop the reconcile with a real conflict, with `main` untouched.
4. **Provision a region.** Eu-west gets its schema, a registered tenant, a copy of that tenant's orders from us-east, an isolation test and a traceability count. Each step shows what it expected and what it read back.
5. **Break the environment.** Lose one row in the copy: the count and checksum disagree and the environment is held back. Leak across tenants: the isolation step fails. Nothing is called live until every step is proven.

## Why it is built this way

- **The harness is real, the agents are scripted.** Worktrees, branches, commits, checks, merges, conflicts and gates are real git and real processes. The agents' edits are written by code, not by a model, so a run is repeatable and the reviewers have something specific to find. Swapping a model in changes only `agents.run_agent`.
- **Disjoint before parallel.** Tasks declare the files they own and the planner refuses overlap up front, because parallel agents on one file is the failure that is slowest to notice.
- **Green checks are not enough.** Each repository's own check passes with the three mistakes in it. Reviewers with an adversarial brief (refute, don't approve) read the whole picture; cross-repo probes catch what is left.
- **Reviewers' findings go back to the right agent.** A finding names the task that owns the file; only that agent reworks, and the reviewers run again. After two rounds with findings still open the run is blocked, not merged.
- **Main moves last.** Task branches merge into an `integration` branch first. Fast-forwarding `main` is the final step, after every gate.
- **Provisioned means proven.** An environment step is done when a read-back matches, not when the command returned.

## Run it locally

```bash
cd projects/cross-repo-agent-fleet
pip install -e ".[dev]"
PYTHONPATH=src uvicorn fleet.api:app --port 8080     # UI on http://127.0.0.1:8080
pytest -q
```

Needs `git` on the path.

## Technical details

- Python 3.11, FastAPI, pydantic. The UI is one static page. Git is driven through subprocess with a fixed identity and no global config.
- `engine.execute` runs: baseline of four repos → ownership overlap check → `git worktree add -b task/<name>` per task (thread pool) → per-repo `check.py` → three reviewers in parallel → rework of the owning tasks only (at most two rounds) → merge of task branches into `integration` → per-repo checks plus four cross-repo probes in a separate process → `merge --ff-only` into `main`. The record returned to the page includes each agent's start and end time, so the overlap of the parallel runs is visible.
- Reviewers (`reviewers.py`) read the working trees: statement-level scan of SQL on `orders` for `tenant_id`, migration and ECS feature-flag checks, and a four-way field and nullability comparison across SDK, API serializer, web type and table column.
- `provision.py` uses two SQLite files as two regions. SQLite has no row-level security, so tenant scoping is a predicate in the read path and the isolation step tests that predicate; on PostgreSQL the same step would run under a restricted role.
- Concurrency: at most two fleets run at once (HTTP 429 otherwise); the last 20 run records are kept in memory.
- Tests (`tests/test_fleet.py`): seeded defects found by the three named reviewers, agents' time windows overlap, reviewers-off run is held by the cross-repo probes, overlap refused, forced overlap ends in a git conflict, environment faults leave exactly the expected steps unproven.
- Limits: the repositories are small and the change is one field; real cross-repo work has far more tasks, and review quality depends on what the reviewers are told to refute.

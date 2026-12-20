# cloud-skills-coverage-planner

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)

A planning tool for the manager of a cloud platform team. You give it the design of the platform (EKS, a database, a VPC, Terraform state, the release pipeline, monitoring, on-call) and the certifications each engineer holds or is studying for (AWS Solutions Architect, DevOps Engineer Professional, SysOps Administrator, Kubernetes CKA and CKAD, Terraform Associate, SRE Foundation). It shows which parts of the platform nobody is certified to run, which depend on one person, what is weak in the design itself, and the order in which to certify people to remove the most risk per week of study.

**Live:** https://cloud-skills-coverage-planner-demo.tanglement.ai (all data synthetic: a made-up order platform and five made-up engineers).

## Try it in three minutes

1. Press **Analyze the sample platform**. The banner shows the coverage risk now and after the plan.
2. On **Skill gaps**, the top rows are the incident-management skills of the on-call process: nobody holds them, and the process is critical.
3. Open **Design review**: the order database sits in one zone and shares its datastore with another service; the VPC has no alarms; the release pipeline is not defined as code.
4. Open **Certification plan**: each step names a person and a certification, with the risk before and after. A certification someone is already studying costs half the weeks.
5. Press **Bring your own JSON**, drop one engineer's certifications, and run it again: the plan changes.

## Why it is built this way

- Plain functions decide everything; there is no model in the loop, so the same input always gives the same plan.
- A plan is only shown with its re-check: the certifications are applied to the team and the same coverage rules are run again, and the "after" number comes from that run.
- Certification domains are mapped to skill areas (for example CKA covers cluster operation, workloads, networking, storage and troubleshooting), so a component is covered by what people are certified in, not by job titles.

## Run it

```bash
cd projects/cloud-skills-coverage-planner
pip install -e ".[dev]"
uvicorn cscp.api:app --port 8030      # open http://127.0.0.1:8030
pytest -q
```

## Technical details

- **Input.** `components`: `name`, `kind`, `criticality` (1 to 3), `stateful`, `multi_az`, `iac`, `alarms`, `shared_with`, `skills`. `team`: `name`, `certs`, `studying`. Unknown skills, unknown certifications, duplicate names and a criticality outside 1 to 3 are refused with a 422.
- **Coverage.** A skill is uncovered with zero certified holders and single-person with one. Risk is criticality times 3 (uncovered) or times 1 (single-person).
- **Design rules.** `DS-HA-001` stateful in one zone, `DS-IAC-001` not defined as code, `DS-OBS-001` no alarms, `DS-BND-001` shared datastore.
- **Plan.** Greedy: at each step the person and certification with the most risk removed per week of study, halved for a certification already in progress, at most six steps. `team_wide_minimum` is the exhaustive fewest-weeks set of certifications covering every gap skill.
- **Endpoints.** `GET /health`, `GET /api/sample`, `GET /api/catalog`, `POST /api/analyze`.
- **Stack.** Python 3.11, FastAPI, pydantic, one static page; container with a 128 MB budget.

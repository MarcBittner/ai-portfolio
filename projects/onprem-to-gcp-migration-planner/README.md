# onprem-to-gcp-migration-planner

Plans a move from a data center to Google Cloud. It takes a server inventory, a month of observed traffic, the old firewall rules and the owners' notes, and answers: where does each server go, what has to move together, in which week, and is it safe to cut over. It writes the Terraform, the Cloud Build pipeline and the runbook from that same plan. An AI reads the free-text notes for the surprises that never show up in an inventory export.

**Live:** https://onprem-to-gcp-migration-planner.demo.tanglement.ai · Synthetic company, servers, traffic and prices.

![The planner on the sample estate](docs/screenshot.png)

## Try this (about 3 minutes)

1. Press **1. Read an owner note with AI**. The note for the EDI gateway hides two things: partners allow-list the current public IP, and someone restarts a service by hand every Monday. Each finding quotes the note. Type your own note to try it.
2. Press **2. Try to cut over**. The wave is **refused**: blockers are open, earlier waves have not moved, and the refusal is logged.
3. Press **3. Clear the blockers and cut over**. It resolves the first wave still waiting, rehearses the restore, cuts over (simulated) and writes a short briefing for the customer. Press it again for the next wave.
4. Press **4. Terraform, pipeline, runbook**. Switch between `main.tf`, `cloudbuild.yaml` and `runbook.md`.
5. Press **5. Score the note reader** to see per-class precision and recall of the offline rules.

## Why it is built this way

- **Code decides, the model reads.** Placement, move groups, waves and gates are small tested functions. The model's one job in the plan is to notice risks in prose.
- **A model can only add caution.** Keyword rules set a floor. A model finding is accepted only if it names a known risk and quotes the note word for word. It can never clear a risk the rules found.
- **Chatty servers move together.** Hosts joined by database or file traffic are one move group, so no wave leaves an application querying its database across a VPN.
- **Cutover is a gate.** Open blockers, wave order and a restore rehearsal are checked, and every refusal and action is logged.
- **Works without a model.** The page says who answered, including when only the offline rules did.

## Run locally

```bash
cd projects/onprem-to-gcp-migration-planner
./run.sh setup
./run.sh serve     # http://127.0.0.1:8031
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no database. Session state (resolved blockers, rehearsals, cutovers, audit) is in memory, 300 sessions. Container: `Dockerfile`, serves on `$PORT`, `GET /health`.
- `plan.py`: placement is GKE Autopilot for stateless Linux web and API, Cloud Run jobs for batch, Cloud SQL for MySQL and Postgres, Filestore for NFS, Compute Engine for the rest and for databases with custom code; hardware or multicast dependencies stay on premises. Sizing is p95 CPU at 60% target and p95 memory at 75%, priced with flat illustrative rates. Move groups are a union-find over ports 3306, 5432 and 2049. Waves are packed lowest risk first into weeks 4 to 11 of a 12-week plan.
- `notes.py`: sentence-level patterns with negation handling, plus the shared free gateway (`LLM_GATEWAY_URL`). A flag only the model found is fed back into the plan for that session, so it can change a server's destination or block its wave.
- `brief.py`: the briefing is rejected if it contains any number that is not in the computed facts.
- `artifacts.py`: `main.tf` passes `terraform validate` with the Google provider 6.x (VPC, private service access, private Autopilot cluster, Cloud SQL with HA and point-in-time recovery, Filestore, Compute Engine, one firewall rule per observed flow). The pipeline plans on every push; apply belongs to a trigger that requires approval. It assumes `infra/` and `services/<name>/` folders.
- `evaluate.py`: 30 labelled notes with negations and paraphrases. The notes and patterns were written together, so this is a regression guard, not a benchmark. Offline overall precision 1.0, recall 0.59; gate 0.9 and 0.55. `python -m migration_planner.evaluate --llm` adds the model.
- Limits: no real discovery agent (use Migration Center for that), no VPN or Interconnect resources in `main.tf`, internet-facing load balancers are not generated, and cutovers are simulated.

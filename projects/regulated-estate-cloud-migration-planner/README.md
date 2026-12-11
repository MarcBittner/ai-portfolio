# regulated-estate-cloud-migration-planner

Plans the move of an on-premises data center to the cloud. You give it a server inventory: hosts, roles, ports, what depends on what, and the owners' free-text notes. It picks a cloud service for each host, groups the move into waves in dependency order, writes the Terraform for the landing resources, and produces a cutover runbook with copy times, a health check and a rollback per host. The default sample is a card payments data center: an authorization API, a core ledger database in PCI scope, settlement file transfer, a fraud warehouse, an audit log collector and a hardware security module. A language model reads the messy notes and writes a short customer summary; plain code makes every decision and checks every model answer.

**Live:** https://regulated-estate-cloud-migration-planner.demo.tanglement.ai. All data is synthetic.

## Try it in three minutes

1. Leave **card payments data center (12 hosts)** selected and press **Plan**. The ledger lands on RDS, the authorization containers on ECS, the .NET portal on EC2, settlement files on EFS and the fraud warehouse on Redshift. Each row says who decided: a rule, the model, or a keyword fallback.
2. Look at the two hosts that go to **manual-review**: the hardware security module holding the PIN keys and an overnight fraud job with no clear shape. The planner does not guess where key material goes; a person decides (a cloud HSM, or keeping it on premises over private connectivity).
3. Read the **cutover runbook**: wave 1 moves the ledger, cache and log collector before anything that depends on them, with data-copy hours, a health check and the rollback for each host. The edge load balancer moves last, after its back ends.
4. Open the **Terraform** and **CloudFormation** tabs. The badge says the generated Terraform has 0 lint findings (encryption, no public database, no open SSH, backups, tags).
5. Press **Write the customer summary**: a plain-language brief for the customer. If the model states a number that is not in the plan, the reply is thrown away and a template is shown, with the reason.
6. In **Lint a hand-built Terraform file** press **Load the hand-built sample**, then **Lint**: eight classes of problem, including a public database and a hard-coded password.
7. Select **dependency cycle** and Plan to see the error case.

## Why this fits a cloud engineering lead role

The role designs cloud environments and migrations across Azure and AWS for customers: assess existing infrastructure and dependencies, sequence the moves, plan connectivity, resiliency and rollback, and explain the choices. This demo does that loop on a regulated estate. The planner targets AWS; the same plan maps one to one onto Azure (RDS to Azure Database for PostgreSQL, ECS to Container Apps, EFS to Azure Files, Redshift to Synapse, the HSM to Managed HSM or Payment HSM).

## Why it is built this way

- Code decides, the model reads. Targets come from rules; the model is asked only about hosts the rules cannot place. Its one-word answer must be an allowed target, a contradicting keyword beats it, and an unsupported \"ec2\" is not accepted as a placement.
- The generated Terraform has to pass the same lint the page offers. That is a test, so the generator cannot drift into producing what the linter rejects.
- It says when it does not know. Hosts that nothing can place go to manual review and get no health check and no resource block.
- The page and the tests run with no model at all. A model answer is labelled with the tier that gave it.

## Run it

```bash
cd projects/regulated-estate-cloud-migration-planner
pip install -e ".[dev]"
uvicorn estate.api:app --port 8040     # open http://127.0.0.1:8040
pytest -q
python -m estate.evaluate              # exit 1 if the placement or lint gate fails
python -m estate.lint main.tf          # lint a file; exit 1 on findings
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to turn the model on.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Container: non-root, `$PORT`, `GET /health`, 192 MB.
- `model.py` validates the inventory (ids, roles, ports, unknown dependencies) and orders waves with `graphlib.TopologicalSorter`; a cycle is a 422 that names the path.
- `classify.py` holds the role rules and the keyword table (whole-word matches). `llm.py` calls `/v1/chat/completions` on the shared gateway with `temperature 0`; classification asks for one word (8 tokens), the summary for about 70 tokens. Offline tier, network failure and a disallowed answer all end in the deterministic path.
- Summary grounding: every digit sequence in the reply must appear in the facts sent. Otherwise the template is shown.
- `iac.py` emits Terraform for EC2, ECS Fargate, RDS, EMR, Redshift, SageMaker, EFS and ElastiCache; CloudFormation for the EC2 and RDS subset only (the rest is listed as Terraform-only in the output). Copy-time estimates use `math.fsum` and assume a 500 Mbit/s link.
- `lint.py` is block-level regexes over resource blocks, not an HCL parser. For real pipelines use tflint, checkov or OPA; this exists to gate the demo and show the idea.
- Eval: 17 labelled hosts (rule-placed and notes-only) plus the eight lint rules against the hand-built sample. Offline, deterministic.

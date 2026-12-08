# legacy-estate-aws-cutover-planner

A planner for moving a hand-built server estate to AWS. You give it an inventory (hosts, roles, ports, what depends on what, free-text notes). It picks an AWS service for each host, orders the move into waves, and writes the Terraform, CloudFormation, Jenkinsfile and Consul health checks for it. A second tool lints any Terraform file you paste. A language model reads the messy notes and writes a short customer summary; plain code makes every decision and checks every model answer.

**Live:** https://legacy-estate-aws-cutover-planner.demo.tanglement.ai. All data is synthetic.

## Try it in three minutes

1. Leave **orders platform (12 hosts)** selected and press **Plan**. Twelve hosts land on RDS, ECS, EC2, ElastiCache, EMR, Redshift and EFS. Each row says who decided: a rule, the model (checked), or a keyword fallback.
2. Look at the five hosts with no usable role. The model reads their notes as a second opinion and the page names which model answered. Where a notes keyword exists ("hadoop and spark"), the keyword wins if the model disagrees, and the row shows both. Where there is no keyword ("scores churn risk for every customer"), a specific model answer is accepted and labelled; a bare "EC2" is treated as a guess and sent to a person. The vendor appliance nobody understands ends up as **manual-review**: the planner does not guess.
3. Open the **Terraform**, **CloudFormation**, **Jenkinsfile** and **Consul checks** tabs. The badge above them says the generated Terraform has 0 lint findings.
4. Read the **cutover runbook**: waves follow the dependency order, with the data-copy method and hours, a health check per host, and the rollback.
5. Press **Write the customer summary**. If the model states a number that is not in the plan, the reply is thrown away and a template is shown instead, with the reason.
6. In **Lint a hand-built Terraform file** press **Load the hand-built sample**, then **Lint**: eight classes of problem (open SSH, hard-coded password, public database, unencrypted storage, missing tags, old metadata service, short backups, pinned AMI).
7. Press **Run eval** for per-class placement accuracy and the lint check. Select **dependency cycle** and Plan to see the error case.

## Why it is built this way

- Code decides, the model reads. Targets come from rules; the model is asked only about hosts the rules cannot place. Its one-word answer must be an allowed target, a contradicting keyword beats it, and an unsupported \"ec2\" is not accepted as a placement.
- The generated Terraform has to pass the same lint the page offers. That is a test, so the generator cannot drift into producing what the linter rejects.
- It says when it does not know. Hosts that nothing can place go to manual review and get no health check and no resource block.
- The page and the tests run with no model at all. A model answer is labelled with the tier that gave it.

## Run it

```bash
cd projects/legacy-estate-aws-cutover-planner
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

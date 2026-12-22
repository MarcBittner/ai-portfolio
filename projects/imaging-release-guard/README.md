# imaging-release-guard

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://imaging-release-guard-demo.tanglement.dev

![release guard screen after a rollback](docs/screenshot.png)

A medical imaging service takes a scan order from a doctor, books the patient, receives the scan and sends the report back. A bad software release can leave a patient waiting. This demo releases a new version to a few orders first, sends traffic back by itself when something goes wrong, and refuses to release a service whose cloud settings were changed by hand. All data is invented.

## Try it
1. Leave **Scheduling 5.4.0**, **Version that answers OK but orders stop moving** and **Canary** selected. Press **Run release**. It rolls back at 25% because of stuck orders, after 15 orders reached the faulty version.
2. Set **Rollout** to **Blue-green: all at once** and press **Run release**. The same fault now reaches 60 orders.
3. Set **Service** to **Report delivery 3.8.0** and **Version behaviour** to **Healthy version**. Press **Run release**. It is refused, because the public access block on report storage was switched off by hand.
4. Under **Terraform drift**, press **Revert to Terraform** below **Public access block switched off on report storage**. The Report delivery card turns to **Ready to release**.
5. Press **Run release** again. The version is promoted.

## Why it is built this way
- A release is judged on orders stuck as well as errors and latency. A version can answer every request and still leave orders sitting still.
- Drift blocks only the service it touches, so one hand edit does not stop every team.
- The compliance checks read the Terraform plan, the same file a pipeline already produces, so they run before anything changes and again against what is running.
- The load balancer rule ignores changes to its traffic weights. The release controller owns them, and they would otherwise show as drift during every rollout.

## Technical details
- Terraform 1.9 with the AWS provider: one `service` module (blue and green target groups, weighted listener rule, security group) used by all four services, plus `database` and `phi_bucket` modules.
- `src/releaseguard/plan.json` is real `terraform show -json` output for that code, trimmed to the planned resources.
- Python 3.11 and FastAPI, one static page, one container.
- The same checks run as a pipeline step: `python -m releaseguard.cli plan.json live.json` exits 1 on a failed check or on drift.
- Tests (pytest) cover the plan checks, drift detection, the release block, rollback for each fault and the command line exit codes.
- Not included: AWS access. The running state and the traffic metrics are simulated, and **Revert to Terraform** does not run Terraform.

```sh
docker build -t imaging-release-guard . && docker run -p 8080:8080 imaging-release-guard
```

Rebuild the plan, with no AWS account:

```sh
cd terraform && terraform init && AWS_ACCESS_KEY_ID=x AWS_SECRET_ACCESS_KEY=x terraform plan -var offline=true -out=p.bin && terraform show -json p.bin
```

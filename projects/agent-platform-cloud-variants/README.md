# agent-platform-cloud-variants

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A company that runs AI agents inside its customers' clouds has to get the same platform on whichever cloud the customer uses. This project is that platform written out for Oracle Cloud and Azure, with AWS and GCP alongside, and a gate that stops a change from quietly taking a guarantee away on one of them.

**Live:** https://agent-cloud-variants-demo.tanglement.dev · Nothing is applied to a cloud account.

## Try it

1. The first table checks all four clouds against the same requirements.
2. Pick a change, such as giving the Oracle cluster API a public address, and run the gate.
3. Onboard a customer: you get the Terraform variables file and the Flux definition.
4. Kill an agent worker just after it writes an order, with idempotency keys on and then off.

## What differs between clouds

| Need | Oracle Cloud | Azure | AWS | GCP |
|---|---|---|---|---|
| Identity for agent pods | workload identity policy (enhanced clusters only) | federated managed identity | EKS Pod Identity | GKE Workload Identity |
| NetworkPolicy enforcement | Calico, installed by Flux | Cilium, built in | VPC CNI setting | Dataplane V2 |
| Node autoscaling | cluster autoscaler add-on | node pool setting | node group bounds (needs an autoscaler in cluster) | node pool setting |

## Limits

- The Terraform is validated by `terraform validate` in CI, not applied to real tenancies.
- The AWS and GCP variants are leaner than the Oracle and Azure ones.
- The agent's plan in step 4 is scripted; no model is called.
- The container image reference is a placeholder registry.

## Technical details

- `terraform/<cloud>/`: one root module per cloud with the same inputs and outputs.
- `k8s/base` and `k8s/overlays/<cloud>`: Kustomize, reconciled by Flux.
- `src/variants/contract.py`: the checks, run on parsed HCL and YAML.
- `ci.sh`: ruff and pytest, then `terraform fmt`, `init` and `validate` and a Kustomize build for each cloud, then the container image.

Run it: `pip install -e .[dev] && uvicorn variants.api:app`

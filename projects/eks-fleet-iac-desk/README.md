# EKS fleet and IaC desk

The questions a platform engineer on a multi-account AWS and Kubernetes estate asks before something breaks: which clusters are about to hurt, can the accounts reach each other safely, and what does this Terragrunt change touch before it is merged. Nothing here touches a real cloud; the examples are a fictional analytics company.

**Live:** https://eks-fleet-iac-desk.demo.tanglement.ai

## Try it (about three minutes)

1. **EKS fleet** opens on three clusters. Press **Check**. The prod us-east-1 cluster carries the high findings: a data node pool that is spot-only with no CPU limit, Cilium without default-deny, an ArgoCD app tracking `HEAD`, another failing to auto-sync. The eu-west-1 cluster is clean.
2. **AWS accounts**: a data account whose VPC overlaps prod, a peering with a route on one side only, a role open to any principal, a vendor role with no ExternalId.
3. **Terragrunt change**: choose *Bump the EKS module*. Three units are planned on the PR, in order, and the module change gets a canary warning. Choose *Change the prod VPC*: the database unit is held for a human apply. Choose *Docs only*: nothing is planned.
4. Edit the JSON and run it again.

## Why it is built this way

- A fleet review that only lists settings is noise. Each rule is something that caused an incident: unbounded autoscaling, spot under databases, no default-deny, drift that auto-sync is failing to fix.
- Peering needs routes on both sides and non-overlapping CIDRs. Both are cheap to check before the network is built and expensive after.
- Plan-on-PR should plan what changed and what depends on it, not the whole repo. Apply-on-merge follows dependency order; units with state that cannot be recreated stay manual.

## Technical details

FastAPI, no model, deterministic rules. `fleet.py` (Karpenter, Cilium, ArgoCD), `org.py` (CIDR overlap with `ipaddress`, routes, role trust), `iac.py` (changed files to affected units, transitive dependents, topological order, shared-module fan-out). Run `pip install -e ".[dev]" && pytest`; serve with `python -m fleetdesk`. Port from `PORT`, default 8080.

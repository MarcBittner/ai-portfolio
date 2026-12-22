# Infrastructure

**Validated and run against a local stand-in. Never applied to an AWS account.**

| Folder | What it is |
|---|---|
| [`terraform/`](terraform/) | ElastiCache module (cluster mode, Multi-AZ, encryption, a review user that can only read cluster facts, alarms) and an example root |
| [`plans/`](plans/) | Plan and state JSON written by Terraform, one folder per change to review |
| [`k8s/`](k8s/) | The review tool on Kubernetes, and a 6-node Redis Cluster to test against |

## Check it

```
./check.sh
```

It runs `terraform fmt`, `validate`, `test` with a mocked provider, `tflint`, the plan-file tests,
a fresh plan run compared with the committed files, and `kubeconform`. No AWS account and no
credentials. The first run downloads the tools, the provider and the schemas.

## What was run where

| Thing | How far it was taken |
|---|---|
| Terraform module | `validate` and mocked `terraform test`. Never applied. |
| Plan JSON | Real `terraform plan`, against a prior state built by a script. See [plans/README.md](plans/README.md). |
| Kubernetes manifests | Applied to a 4-node kind cluster (three labelled zones) on 2026-12-22: [saved output](k8s/kind-check-output.txt). |
| `cachecheck` in that run | A **stand-in** image ([k8s/standin](k8s/standin/)) with two checks, not the product. |
| ServiceMonitor, PrometheusRule | Schema checked only. The kind cluster had no Prometheus Operator. |
| EKS, ElastiCache, IAM auth, CloudWatch alarms | Not run. |

## Terraform

```hcl
module "cache" {
  source = "./modules/elasticache-cluster"

  name                      = "device-lookup"
  vpc_id                    = var.vpc_id
  subnet_ids                = var.private_subnet_ids
  client_security_group_ids = [var.app_security_group_id]
  review_auth               = "iam"
}
```

Each parameter group setting has its reason next to it in
[main.tf](terraform/modules/elasticache-cluster/main.tf) and in the `parameter_reasons` output.

Choices worth knowing:

- The review user is granted single commands (`INFO`, `CLUSTER SHARDS`, `SCAN`, `SLOWLOG GET` and a
  few more). It has no `@read` category, so it cannot read values with `GET`.
- `review_auth = "iam"` needs engine 7.0 or later and TLS; the token lasts 15 minutes
  ([IAM authentication](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/auth-iam.html)),
  so the client has to renew it. With `password`, the value is write-only and stays out of state.
- Attaching a user group means applications need a user too: pass them in `application_user_ids`.
- Alarm thresholds are our starting points. AWS's guidance on which metrics to watch is
  [here](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.WhichShouldIMonitor.html).
- There are 8 alarms per node, so 48 for the default shape. After changing the number of shards
  outside Terraform, plan again.
- A customer managed KMS key is set at creation. Adding one later replaces the group
  (see [`plans/replace-kms-key`](plans/replace-kms-key/)).

## Kubernetes

Create the Secret from your own secret store. No value is kept here.

```
kubectl -n cache-readiness create secret generic cachecheck-redis \
  --from-literal=username=<review user> --from-file=password=<file>
kubectl apply -f k8s/namespace.yaml
kubectl apply -k k8s/app
kubectl apply -f k8s/monitoring      # needs the Prometheus Operator
```

The manifests call the image as `cachecheck serve`, `cachecheck collect -o` and
`cachecheck review --snapshot`. Set the image in `k8s/app/kustomization.yaml`, and the address
in `k8s/app/config.yaml`. The policy allows egress to the test cluster's pods; for ElastiCache
replace that rule with the cache subnets.

To repeat the kind run:

```
k8s/kind-check.sh                 # builds the stand-in
k8s/kind-check.sh my/image:tag    # or your image
```

It creates its own cluster, limits it to 4 GB and deletes it at the end, also on failure. Four kind
nodes need `fs.inotify.max_user_instances` of about 512. The saved run was made inside a
throwaway Linux VM because the host's limit was 128.

The test cluster spreads six pods evenly over three zones. That does not guarantee that a replica
is in a different zone from its primary; on a real cluster check it from the `CLUSTER SHARDS`
output and node labels.

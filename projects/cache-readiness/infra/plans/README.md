# Plan files

Terraform 1.17.3 wrote every `plan.json` and `state.json` here (`terraform show -json`) from
`../terraform/examples/device-lookup` with AWS provider 6.75.0. No AWS account was used and
nothing was ever created.

## How they are made

```
TERRAFORM=/path/to/terraform ./make-plans.py
```

1. The module is copied to a temporary folder. An `override.tf` gives the provider dummy keys,
   turns off the account lookups and points it at a closed local port. That is why
   `offline` and `http://127.0.0.1:9` appear in the files.
2. `terraform plan` runs once with no state.
3. **The script builds the prior state** from that plan's planned values, as if the baseline
   had been applied. Ids, ARNs and the endpoint are made up and contain `example` or `EXAMPLE`.
4. Control run: a plan of the unchanged baseline against that state must show no changes.
   The script stops if it does not.
5. Each case changes variables and runs `terraform plan -refresh=false`.

So the diffs, `actions`, `replace_paths` and unknown values are Terraform's and the provider's.
The state underneath is built by us, not read from AWS.

A real apply against a local stand-in was tried first: moto 5.2.7 accepted the subnet group,
security group and users, but has no `CreateUserGroup` or cache parameter group actions.

`check.sh` in the folder above runs the script again and fails if the committed files differ
(the `timestamp` field is ignored).

## Cases

The live lab the tool reviews has 3 primaries with 1 replica each.

| Folder | Change | What the tool should say |
|---|---|---|
| `safe-add-replica` | 1 to 2 replicas per shard | in place, nothing replaced |
| `replace-kms-key` | own KMS key for encryption at rest | the group is deleted and created again |
| `risky-settings` | failover and Multi-AZ off, reserve 25 to 5, `allkeys-lru` | failover, reserve and eviction findings |
| `scale-out-add-shard` | 3 to 4 shards | slots move; test first |
| `drift` | `state.json` declares 4 shards, 2 replicas | declared differs from observed |

Each folder has `expected.json`. The node names are under `module.cache`, so read
`child_modules` as well as `root_module` in `state.json`.

AWS requires automatic failover in cluster mode
([Multi-AZ and automatic failover](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/AutoFailover.html)),
so it would refuse that part of `risky-settings` at apply.

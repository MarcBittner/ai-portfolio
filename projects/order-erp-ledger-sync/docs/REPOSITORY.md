# Source control: Git, and moving from TFS or TFVC

This project lives in Git. Branches are short-lived, `main` is protected by the CI workflow `order-erp-ledger-sync-ci.yml`, and every push builds, tests against SQL Server, scans and builds the container.

The commands below are the usual way to move a TFVC (Team Foundation Version Control) repository to Git. They are the documented procedure, not something this demo has run against a TFS server.

| Step | Command or tool |
|---|---|
| Convert history | `git tfs clone https://<tfs>/<collection> $/Project/Main --branches=auto` (git-tfs), or Azure DevOps "Import repository" for a TFVC project under 180 GB |
| Map authors | `git-tfs` authors file (`--authors=authors.txt`) so history shows real names |
| Clean up | Move build outputs and packages out of history, add `.gitignore`, replace TFVC checkout locks with branch and pull-request review |
| Branching | TFVC branch per release becomes `main` plus release tags; long-lived feature branches become short branches merged by pull request |
| Builds | TFS build definitions (XAML or vNext) become a pipeline file in the repo: Azure Pipelines YAML or GitHub Actions, as here |
| Cutover | Freeze TFVC to read-only, run a final incremental `git tfs fetch`, push to the new remote, point the build at it |

TFS and Azure Repos both serve ordinary Git remotes, so the same repository can be pushed to either and the pipeline file is the only part that differs (`azure-pipelines.yml` instead of `.github/workflows`).

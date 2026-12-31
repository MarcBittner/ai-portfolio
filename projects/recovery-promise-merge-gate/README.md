# Recovery promise merge gate

A software service promises how fast it is back after losing a cloud region, and how much data may be lost.
A merge request can break that promise without anyone noticing. This gate reads the Terraform and Kubernetes
files of the target branch and of the merge request, and blocks the request when a promise would no longer hold.

**Live demo: [recovery-promise-merge-gate.demo.tanglement.ai](https://recovery-promise-merge-gate.demo.tanglement.ai)**

The pediatric practice software, its files, its promises and its numbers are invented. No cloud account is touched.

![A merge request blocked because three recovery promises would break](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/recovery-promise-merge-gate/docs/screenshot.png)

## Try it

1. Press **Take the tour**, or pick `!42` and press **Check this merge request**: 3 of 6 promises break.
2. Press **Add the repair and check again**: it passes.
3. Try `!41`, which passes, then `!43` and `!44`, which do not.

## What it does

| Part | What it does |
|---|---|
| Check | Judges both file sets and compares each promise: time to be back and data lost |
| Why | Shows the file line behind a broken promise and the recovery steps that decide the time |
| Repair | Adds a ready-made change for the gaps it has one for |
| Comment | Writes the text for the merge request |
| Command line | `python -m mrgate TARGET_DIR MERGE_REQUEST_DIR` exits 0 passed, 1 blocked, 2 unreadable |

A merge request that removes or loosens a promise in `recovery.yaml` is blocked too.

## Limits

Only the resource types named on the page are judged. A value the reader cannot work out counts as unknown.
Recovery times come from the drill figures in `recovery.yaml`; they are not measured by this tool.

## Run it

```
pip install -e ".[dev]"
pytest
uvicorn mrgate.main:app --port 8080
```

The reading and judging code comes from our earlier `region-recovery-promise-desk`; the comparison of two
branches, the examples, the command line and the page are new here.

`src/mrgate/_vendor` holds python-hcl2 and lark with their MIT licences. One import in python-hcl2 was changed
from the `regex` package to `re`.

# Platform case desk

A support engineer gets pages of output from a customer's OpenShift cluster and its servers. This app reads them and
returns the cause with the lines that show it, an upgrade gate, the text for the vendor and an update for the customer.

**Live demo: [platform-case-desk.demo.tanglement.ai](https://platform-case-desk.demo.tanglement.ai)**

The cases, names and serial numbers are made up. Nothing you paste is stored.

## Try it

Press **Start the tour**, or pick a case and press **Trace the cause**. You can also paste your own output, each block
starting with its command (`$ oc get co`).

## What it reads

`oc get` for clusterversion, co, nodes, mcp, pdb, vmi, Argo CD applications, managedcluster and events;
`journalctl -k`, `multipath -ll`, `ip -s link`, `ipmitool sel list`.

## What it decides

Lost SAN paths and the etcd trouble they cause, uncorrectable memory errors, disruption budgets that block a drain,
link errors, virtual machines that cannot live-migrate, drifted Argo CD applications and clusters ACM cannot reach.
Trouble that no line explains is reported as unexplained. The upgrade gate says GO only when every output it needs
was pasted and nothing blocks.

## Limits

The rules are fixed and narrow; no model is used and nothing connects to a cluster. The sample output is written by
hand after the usual formats and has not been captured from a real cluster.

## Run it

```
pip install -e ".[dev]"
pytest -q
uvicorn casedesk.api:app --app-dir src --port 8080
```

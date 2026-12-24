# Claims

App: `uvicorn variants.api:app` on a local port, driven in Chromium. The extra cases used a short Python script against `variants.contract` and a copy of the project.

- "The verdict comes from the files." | src/variants/contract.py:148, src/variants/api.py:33 | in a copy, set is_public_ip_enabled to true in terraform/oci/main.tf with the server running: GET /api/matrix then failed OCI and passed the other three
- "Each prepared bad change is blocked for its own reason." | src/variants/changes.py:36, tests/test_platform.py:26 | pytest runs the six bad changes and compares the failed id; in the page the public API and Calico changes were blocked and the memory change allowed
- "A second, public cluster added beside the private one still passes." | src/variants/contract.py:41 | appended a second OCI cluster with a public endpoint to the parsed files: no check failed
- "All clouds share the same inputs and outputs." | src/variants/contract.py:151, tests/test_platform.py:37 | the interface row passes for four clouds; renaming an output fails it with the name
- "Limit: Oracle Cloud and GCP need extra inputs, which the generated file lists as comments." | src/variants/onboard.py:10, src/variants/onboard.py:33 | pressed Generate for OCI: three commented TF_VAR lines
- "A crash does not write the order twice." | src/variants/runtime.py:30 | killed the worker after each of steps 1 to 4 with keys on: one order each time; with keys off after step 2: two orders
- "Thirteen requirements are checked for four clouds, and each cell says "pass"." | src/variants/contract.py:296, src/variants/contract.py:149 | counted the rows of the table and of the check result: 13; no cell said FAIL
- "Applies one of seven prepared changes to the files in memory and runs the contract on the result" | src/variants/changes.py:7 | counted the options in the list: 7
- "The modules have not been applied to a real account by this project." | ci.sh:6 | ci.sh runs init without a backend and validate; no script in the project applies
- "The network policy allows port 443 to any address." | k8s/base/agent-worker.yaml:82 | read the manifest: the 443 rule has no destination
- "On AWS the node group has bounds, but no autoscaler is installed." | terraform/aws/main.tf:81 | read terraform/aws and k8s/overlays/aws: no autoscaler add-on or manifest

## Not run

- The Try it steps on the live address: the network here refuses it. They were done on a local copy.
- `terraform validate`: the provider registry is refused here. `terraform fmt -check` passed for the four modules, and `kubectl kustomize` built the four overlays.
- The container image: not built. Local Python was 3.13, the container uses 3.11.

## Pictures

Pending: docs/main.webp and docs/after.webp are added by a script.

## Unsure

Nothing left in the README.

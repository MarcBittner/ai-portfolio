# Who loses their connection if you merge this network change

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://network-change-cutoff-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.26](https://img.shields.io/badge/Go-1.26-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Terraform 1.17](https://img.shields.io/badge/Terraform-1.17-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)
[![Terraform Plugin Framework](https://img.shields.io/badge/Terraform_Plugin-Framework-844FBA)](https://developer.hashicorp.com/terraform/plugin/framework)

One harmless-looking line in a network kept as code can cut off a warehouse. Before the change goes live,
this app says which connections would stop, on which device, and which line does it.

**Live demo: [network-change-cutoff-check.demo.tanglement.ai](https://network-change-cutoff-check.demo.tanglement.ai)**

The network, its sites, devices and addresses are all made up.

![A route change stopped, with the way of the traffic and the line that does it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/network-change-cutoff-check/docs/screenshot.png)

## Try it

1. The page opens on a warehouse route made tidier: **Stopped: warehouse scanners lose the order system and the name server**. The request arrives, but the internet firewall drops the answer.
2. Press **Fill in a tidier route that cuts nobody off**, then **Check this change**: **Passed and applied**.
3. Under **Somebody changes a device by hand**, press **Make this hand change**. A firewall rule added by hand opens the database; it is found and removed.
4. In **What the hand does**, choose "points the warehouse route on the data center core router at the internet firewall" and press it again. Terraform's own read finds it.
5. Press **Reset sample data**.

## What it does

| Part | What it does |
|---|---|
| The change | One route or firewall rule, and its new value, picked from lists |
| Plan | Terraform plans it with a provider written for these devices |
| Check | Compares all traffic before and after; applies the change only if it is safe |
| Hand change | Changes a device behind Terraform's back, finds it and puts it back |
| Pipeline | `cutoffcheck check` exits 0 to pass, 1 to stop, 2 if it cannot tell ([Jenkinsfile](Jenkinsfile)) |

## Who runs it this way

- [Batfish, validating a forwarding change](https://batfish.readthedocs.io/en/latest/notebooks/linked/introduction-to-forwarding-change-validation.html): a change must have its effect and cause no collateral damage, checked by searching for traffic delivered before and not after.
- [Terraform plugin framework, read](https://developer.hashicorp.com/terraform/plugin/framework/resources/read): the read step refreshes all values so that drift shows.
- [Terraform, resource drift](https://developer.hashicorp.com/terraform/tutorials/state/resource-drift): a change made outside Terraform is found by comparing state with the real thing.

## Why it is built this way

- **All traffic, not test packets.** Addresses and ports are cut at every border either network names, so one packet answers for each piece. A test compares this with a separately written walk of random packets.
- **An answer that cannot come back counts.** A firewall lets an answer through only if it saw the request, so a change can break a connection whose request still arrives.
- **A hand change is found two ways.** Terraform's read shows an edited value. A rule nobody wrote is invisible to it, so the device's full list is compared with the state.
- **Standards are tested code.** Nothing from the internet connects inward, only the order system reaches the database, no private address leaves, nothing loops.
- **Nothing is applied on stale news.** Apply refuses if the devices changed after the plan. After a half-done apply, the next plan lists what is left.

![A hand-added firewall rule found by comparing the device with the state](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/network-change-cutoff-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> W[Go web server]
  W -->|plan, show, apply| T[Terraform]
  T --> P[netlab provider in Go]
  P -->|HTTP| D[Device service in Go]
  W -->|plan JSON| E[All-traffic comparison]
  W -->|list all| D
```

## Stack

| Layer | Choice |
|---|---|
| Server, command, device service | Go 1.26 standard library |
| Provider | Terraform plugin framework |
| Code edits | HashiCorp HCL |
| Terraform | 1.17, provider loaded from a folder in the image |
| Page | Plain HTML, CSS and JavaScript |
| Tests | Go tests with real Terraform |
| Container | Docker, Python slim base |

## Run it

Needs Go 1.26 and Terraform 1.17 on the path. Then open http://localhost:8080.

```bash
cd projects/network-change-cutoff-check
go build -o cutoffcheck ./cmd/cutoffcheck
go build -o terraform-provider-netlab ./cmd/terraform-provider-netlab
d=mirror/registry.terraform.io/local/netlab/1.0.0/$(go env GOOS)_$(go env GOARCH)
mkdir -p $d && cp terraform-provider-netlab $d/terraform-provider-netlab_v1.0.0
export PROVIDER_MIRROR="$PWD/mirror"
./cutoffcheck serve
```

For the pipeline command, run `./cutoffcheck devices` in a second shell, then `./cutoffcheck check -dir network` and `./cutoffcheck apply -dir network`.

Tests: `TF_ACC=1 TF_ACC_TERRAFORM_PATH=$(command -v terraform) go test -race ./...`

## Technical details

- **Privacy:** no sign-in, no typed input. A random cookie names your private copy.
- **Data:** 6 devices, 25 routes, 30 firewall rules, 1 address translation, 2 load balancer servers, 8 connections.
- **Limits:** IPv4 only. Rules match destination ports, not source ports. One Terraform run at a time; 40 visitor copies.
- **Measured:** about 100 MB at peak on the server. One plan took 2 to 7 s there, on a small shared machine,; comparing takes about 0.1 s.
- **Assumptions:** firewalls track connections; translation happens after the rules; longest prefix beats lower preference number.
- **Left out:** real devices or cloud accounts, a network map, free-text Terraform.
- **Main choice:** a small comparison for these devices, not Batfish, which reads vendor configurations these devices do not have.
- **Ten times larger:** pieces grow roughly with the square of address borders, so compare only those a changed line can touch.
- **People's data:** none held, so no data protection duty arises here. Real network files would need access control.

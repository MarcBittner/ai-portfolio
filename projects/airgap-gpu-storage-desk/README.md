# Air-gapped GPU Storage Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://airgap-gpu-storage-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![HTML](https://img.shields.io/badge/HTML-E34F26?logo=html5&logoColor=white)](https://developer.mozilla.org/en-US/docs/Web/HTML)

AI training needs fast shared storage. On a cluster with no internet access, installing it often fails, and later it is
hard to say why it is slow. This app checks that a cluster is ready, creates the storage from a manifest,
and names the part that holds a slow volume back: the client, the network or the storage system.

**Live demo: [airgap-gpu-storage-desk-demo.tanglement.dev](https://airgap-gpu-storage-desk-demo.tanglement.dev)**

The clusters, storage systems and speeds are invented and simulated.

![Two slow volumes, one held back by the client and one by the network](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/airgap-gpu-storage-desk/docs/main.webp)

## Try it

1. On the cluster `gpu-train`, press **Mirror missing images**, **Add CA to node trust** and **Reissue array certificate**. The three checks turn to Pass and **Sync cluster** becomes active.
2. Press **Sync cluster**. Three volumes appear. `train-shards` gets 2400 of the 6000 MB/s it needs, and `llm-checkpoints` gets 5600 of 8000.
3. Press "Set nconnect=8 on nfs-dataset", then "Set node MTU to 9000", then **Sync cluster**. Both volumes are faster, but now the storage system is full: `preprocess-scratch` takes more than it declared.
4. Press "Limit preprocess-scratch to 4000 MB/s", then **Sync cluster**. The page says "Every volume gets the throughput its job needs."
5. Press **Delete export** on `train-shards`. It drops to 0 MB/s. Press **Sync cluster** to restore it.

## What it does

| Part | What it does |
|---|---|
| Preflight | Checks the driver images, the trusted certificate authority and the address on the storage certificate |
| Sync | Lists the calls needed to match the manifest, and applies them when you press **Sync cluster** |
| Volumes and data path | Shows what each job needs, what it gets, and the delay in each layer |
| Findings | Names the slow layer and why, and often offers a change |
| Calls made | The latest sync calls and snapshots, newest first |
| Manifest | The Kubernetes YAML for the current revision |

## Why it is built this way

- **A cluster that fails a check is not synced.** The server refuses the sync, not only the button. A missing image is cheaper to find before the rollout than during it. Limit: the checks cover three known problems, and their fixes change the simulated cluster directly, without a manifest revision.
- **Sync compares the manifest with what exists.** It does not trust what was sent last time, so an export deleted by hand shows up as work to do. Limit: the drift you can cause here is that one deletion.
- **A speed fix is a change to the manifest.** The button adds a revision, and the cluster changes at the next sync. The file stays the record of what should run. Limit: the revisions are a list in memory, not a Git repository, and no one has to review them.
- **The diagnosis is plain arithmetic.** A deleted export is blamed on storage. Otherwise it compares what the job needs with what the client and then the network can carry, and blames the first that is too small. If both are enough, it blames the storage. Limit: a second problem stays hidden until the first is fixed. When the client and network are big enough, a bandwidth limit set below a job's need, possible only through the API, is wrongly reported as a full storage system.

![The storage system at its limit, with the volume that takes too much](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/airgap-gpu-storage-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|fix, commit, sync| S[Go server]
  S --> P[Preflight checks]
  P -->|all pass| Y[Sync]
  M[Manifest revisions] --> Y
  Y --> C[Simulated cluster and storage]
  C -->|what exists| Y
  C --> D[Data path model]
  D --> F[Finding and proposed change]
  F -->|new revision| M
  M --> K[Kubernetes YAML]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only |
| Page | One HTML file with plain script, embedded in the binary |
| Output | Kubernetes YAML: StorageClass, PersistentVolumeClaim and VolumeAttributesClass |
| Tests | Go `testing` and `httptest`, plus an `eval` command |

## Run it

Needs Go 1.22 or later. No cluster or key is needed.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/airgap-gpu-storage-desk
go test ./...
go run ./cmd/desk eval        # the guided path, exits 1 if a step fails
PORT=8080 go run ./cmd/desk   # then open http://localhost:8080
```

## Technical details

- **Model:** a node moves 300 MB/s per connection. Its network link carries 1200 MB/s at MTU 9000, or 700 at 1500. When the volumes ask for more than the storage system has, each is cut by the same share. The delays are illustrative.
- **Driver calls:** volume calls in the log use names from the Container Storage Interface, such as `CreateVolume` and `NodeStageVolume`. No driver is called.
- **YAML:** `GET /api/manifests?cluster=gpu-train` returns the manifest as text.
- **Rules:** a volume can grow but not shrink. A snapshot is only a name in a list.
- **Files:** `state.go` holds checks and sync, `datapath.go` the model and the diagnosis, `manifests.go` the YAML.
- **Data:** state is in memory and shared by visitors. **Reset demo** restores it.
- **Tests:** the guided path from refused sync to restored export, a bandwidth limit, and some of the web routes.
- **Not included:** a real cluster, a real storage system, Terraform and sign-in.

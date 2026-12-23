# airgap-gpu-storage-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://airgap-gpu-storage-desk-demo.tanglement.dev

![The desk after the first sync: two training volumes are slow, one at the client and one on the network](docs/screenshot.png)

A platform team has to give AI training jobs fast storage on Kubernetes clusters that have no internet access, and then find out why a volume is slow. This demo checks that a cluster can take the storage driver, creates the volumes from a manifest, and names the part of the path that holds each slow volume back: the client, the network or the storage array. The clusters, arrays and numbers are invented.

## Try it

1. On cluster **gpu-train**, press **Mirror missing images**, **Add CA to node trust** and **Reissue array certificate**. All three checks turn to **Pass** and **Sync cluster** becomes active.
2. Press **Sync cluster**. Three volumes appear. **train-shards** gets 2400 of the 6000 MB/s it needs (client layer) and **llm-checkpoints** gets 5600 of 8000 (network layer).
3. Press **Set nconnect=8 on nfs-dataset**, **Set node MTU to 9000**, then **Sync cluster**. Both are faster, but now the array is full: **preprocess-scratch** is taking more than it declared.
4. Press **Limit preprocess-scratch to 4000 MB/s**, then **Sync cluster**. You see "Every volume gets the throughput its job needs."
5. Press **Delete export** on **train-shards**. It drops to 0 MB/s. **Sync cluster** restores it.

## Why it is built this way

- A sync compares the manifest with what is on the array and the nodes, not with what was sent last time. Changes made by hand show up the same way as new requests.
- A cluster that fails a preflight check cannot be synced. In a disconnected site a missing image or an untrusted certificate is cheaper to find before the rollout than during it.
- Every proposed fix is a change to the manifest, followed by a sync. The reviewed file stays the record of what is running.
- The diagnosis is plain arithmetic on the path, so each answer can be checked by hand and tested.

## Technical details

- Go 1.22, standard library only, one static binary in a distroless non-root image. The page is plain HTML and JavaScript.
- Driver actions use CSI call names (`CreateVolume`, `ControllerPublishVolume`, `NodeStageVolume`, `ControllerExpandVolume`, `ControllerModifyVolume`, `CreateSnapshot`). `GET /api/manifests?cluster=gpu-train` renders the `StorageClass`, `PersistentVolumeClaim` and `VolumeAttributesClass` YAML.
- Model: client limit is nodes x nconnect x 300 MB/s; network limit is nodes x 1200 MB/s at MTU 9000 or 700 at MTU 1500; when the total exceeds the array limit every volume gets the same fraction. Latency figures are illustrative.
- `internal/desk/state.go` holds preflight, plan and sync; `datapath.go` the model and diagnosis; `manifests.go` the YAML.
- Tests run the whole path (refused sync, provisioning, three rounds of diagnosis, a deleted export, a refused shrink), the bandwidth limit and the HTTP API.
- Not included: a CSI gRPC server, a real Kubernetes cluster, Cluster API or k0s objects, PowerScale or VAST API clients, Terraform, sign-in. State is shared by all visitors and resets on restart.

```sh
docker build -t airgap-gpu-storage-desk . && docker run -p 8080:8080 airgap-gpu-storage-desk
```

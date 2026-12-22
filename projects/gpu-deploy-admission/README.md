# gpu-deploy-admission

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://gpu-deploy-admission-demo.tanglement.dev

![a laptop-built GPU notebook rejected with each fix listed](docs/screenshot.png)

Several teams share one GPU cluster, and one careless deploy can reach another team's GPUs, files or secrets. This demo checks each deploy before it runs, refuses the dangerous ones with the fix attached, and applies the routine safety settings itself so teams get them without asking. All teams, images and deploys are invented.

## Try it

1. With **Vision team: GPU notebook built on a laptop** selected, press **Check deploy**. It is rejected with 7 things to fix.
2. Press **Use the fixed manifest**. Two things remain, both about the image: nobody trusted signed it.
3. In the text box change `registry.example/vision/notebook:latest` to `registry.example/vision/trainer:2.4` and press **Check deploy**, then **Use the fixed manifest**. The verdict is **ADMITTED**.
4. Under **Fix the road, not the teams**, 2 of 24 deploys are admitted. Tick **Platform does this** for `pinned-digest`, `hardened` and `no-token`. It rises to 22 of 24.
5. Press **Run the attacks**: 0 of 15 get through. Choose `gpu-scheduler` under **Remove one rule**: 2 of 15 get through.

## Why it is built this way

- A rule is either done by the platform or refused. Settings with one right answer are applied by mutation, so the safe deploy costs the team nothing. Anything that would change what the workload does, such as removing `privileged`, is refused and explained, never changed silently.
- The policy judges the object that would actually run: it mutates first, then checks. Settings cannot pass on a promise.
- Provenance is checked against repository and digest together, so a valid signature cannot be borrowed by another image.
- The attacks are code that runs in the tests. A change that reopens one fails CI.

## Technical details

- Go 1.22. One YAML dependency (`gopkg.in/yaml.v3`); the rest is the standard library. One static binary on a distroless image.
- `POST /admit` takes a Kubernetes `admission.k8s.io/v1` AdmissionReview and returns allow or deny, with a JSONPatch for the platform-applied settings.
- `policy.go` holds the rules, `registry.go` the ed25519 signature check, `scenarios.go` the samples, the 24-deploy fleet and the attacks. The server keeps no state.
- Tests cover the compliant template, each sample, all 15 attacks with the platform settings on and off, the attacks that open when a rule is removed, and the AdmissionReview reply.
- Not included: a cluster install (TLS, webhook registration), a real registry or signing service, workload identity, network policy, or the kernel and container runtime settings that also decide GPU isolation.

```sh
docker build -t gpu-deploy-admission . && docker run -p 8080:8080 gpu-deploy-admission
```

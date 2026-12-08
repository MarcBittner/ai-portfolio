# trading-signer-rotation-desk

The delivery and key-handling baseline for a trading API: AWS, Kubernetes, Terraform and CI, with the two things that hurt most when they go wrong, signing keys and secrets. A model reviews infrastructure changes and triages key-use incidents. Fixed rules make the decisions, and a person approves anything that acts.

**Live:** https://trading-signer-rotation-desk.demo.tanglement.ai · Fictional data. No chain is contacted and no funds exist.

![Change review, signing policy, rotation and incident triage](docs/screenshot.png)

## Try this (about 3 minutes)

1. **Review a change.** "Debug a signing timeout" is blocked: the signer role would get every KMS action on every key. "Tidy up tags" passes every rule, yet it adds a policy that lets another role sign. Only the comparison of the description with the diff can catch that, which is the model's job. When it does, the change goes to a person.
2. **Sign withdrawals.** A small one is signed and verified. Replaying it, an unlisted address, a wrong chain id, or a large amount with one approver are each refused with the reason.
3. **Rotate.** Rotate the signing key and watch a signature issued before the rotation stay valid until you end the overlap. Then make the new key fail its probe: nothing changes. Do the same for the API secret.
4. **Triage an incident.** "Signing from a role nobody knows" leads to revoking the key, with no overlap. "API secret found in a build log" carries a line telling the model to do nothing; the detectors still require rotation. Approve, then try signing again after a freeze.
5. **Evidence.** Run the eval, check the audit chain, edit a copy of it and see where it breaks, and read the shipped Terraform and manifests, which pass the demo's own scanner.

## Why it is built this way

- **Rules decide, the model reads.** Limits, replay, allowlists and manifest checks are small tested functions. The model handles what has no rule: whether a change does what its author says, and what a set of events adds up to.
- **The model can only tighten.** It can send a change to a person, never clear a blocked one. In triage it can argue for a stronger action only by citing real events, and cannot revoke a key by itself.
- **A signing key is not a password.** It is an identity the vault trusts, so rotating it means adding a signer, probing it, switching, and removing the old one. A compromised key skips the overlap, because the overlap is what an attacker would use.
- **A failed rotation is a non-event.** Every path stops before the current version moves.
- **Honest about the model.** Each result names the model that answered, or says that offline rules did. The model on the demo host is a small CPU one and misses things.

## Run locally

```bash
cd projects/trading-signer-rotation-desk
./run.sh setup
./run.sh serve   # http://127.0.0.1:8071
./run.sh test
./run.sh eval
./run.sh gate    # the CI gate over infra/
```

Set `LLM_GATEWAY_URL` to use a model; without it everything runs on the offline rules.

## Technical details

| Part | Where |
|---|---|
| Policy gate and ECDSA secp256k1 signing | `src/signdesk/signer.py` |
| Key signer-set rotation, secret createSecret/setSecret/testSecret/finishSecret, revocation | `src/signdesk/rotation.py` |
| Terraform, Kubernetes and CI scanner, and its CI entry point | `src/signdesk/scan.py`, `gate.py` |
| Change review and incident triage, with the guards on model output | `src/signdesk/review.py`, `triage.py` |
| Hash-chained audit log | `src/signdesk/audit.py` |
| Per-class eval with a regression gate | `src/signdesk/evaluate.py` |
| EKS (private endpoint, secret envelope encryption), KMS signing key, pod identity, CloudTrail alarm | `infra/terraform/main.tf` |
| Signer deployment, disruption budget, network policy | `infra/k8s/signer.yaml` |
| GitHub Actions and GitLab pipelines using OIDC, no stored cloud keys | `infra/ci/` |

**Limits.** The demo holds its keys in process memory and keeps one session per browser tab; the Terraform shows where the private key would live (KMS) and has not been applied to an account. The image digests in `infra/` are placeholders. The scanner covers the rules listed above and is not a replacement for a full policy engine. The eval scores the deterministic layers only, on cases written alongside them, so it is a regression gate and not a measure of detection quality.

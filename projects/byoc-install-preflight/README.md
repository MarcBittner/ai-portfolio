# byoc-install-preflight

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A preflight for installing a control plane into a customer's own AWS account (bring your own cloud). Before anything is installed it checks what would stop the install: the customer's service control policies (SCPs), their egress proxy, private networking, Kubernetes and release version skew, permission boundaries, and any standing vendor access. For each problem it says who has to act, the customer's team or our own install plan, and proposes a narrow fix that it re-checks. A language model writes the short note to the customer's security team; it never decides what blocks the install.

**Live:** https://byoc-install-preflight.demo.tanglement.ai. The accounts are synthetic and nothing is changed in any account.

## Try it in three minutes

1. The page opens on a **regulated bank, first install**: nine checks, eight fail. Each failure shows the numbers behind it: the SCP statement that denies 2 of the 7 actions the install needs, the one required domain (of 3) the proxy does not allow, the 2 of 4 private endpoints missing because the VPC has no NAT, the cluster one minor version below the window.
2. Each problem is marked **customer action** or **install config**. Fixes are narrow: exempt one installer role in one SCP statement, add exactly one domain to the proxy allowlist, bypass TLS inspection for the one mutual-TLS domain. Never a removed guardrail. The right-hand document is the account with every fix applied and checked again: no problems left.
3. Open **Requests to the customer**. Sending is off until a named engineer approves this exact plan; then five change requests are drafted (not sent: this is simulated), each written to the audit log.
4. Open **What the agent did**: the preflight agent ran with a 15 minute read-only credential, and every check is one read call in a hash-chained log. No standing access, no writes.
5. Load **Older release, one proxy gap** (a release two minors behind the control plane) and **Prepared account (control)**, where every check passes. **Bring your account** takes your own document; **Eval** scores the checks against stored answer keys.

## Why it is built this way

- The install is a repeatable plan, so the surprises have to come before it starts. Every check here is one the customer's security team would raise in review; running them first turns a failed install into a short list.
- Code decides, the model narrates. SCP evaluation, wildcard matching of proxy allowlists, the version window and the skew limit are plain tested functions. The model's note is shown only if every number in it appears in the facts it was given; otherwise a template is shown, and the label says so.
- Compatibility is explicit: a release supports a window of Kubernetes versions, a deployment may trail the control plane by one minor release, and the supported regions are a list.
- Asks are scoped. The customer is asked for the smallest change that works, and the preflight agent itself runs with scoped, short-lived, read-only access, with every action logged and any change to a customer account gated on a named approver.
- A fix is only offered if it holds: it is applied to a copy, the checks are run again, and the fix must clear its problem without creating a new one. A problem with no safe fix says so and has no patch.

## Run it

```bash
cd projects/byoc-install-preflight
pip install -e ".[dev]"
uvicorn preflight.api:app --port 8052      # open http://127.0.0.1:8052
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-written notes.

## Technical details

- **Document.** One YAML file: `install` (`release`, `region`, `k8s_version`, `installer_role`, optional `permission_boundary`) and `account` (`scps`, `network`, `egress_proxy`, `trust`). An SCP statement is either `deny_actions` with `except_roles`, or `deny_outside_regions`. Bad input is a 422 naming the problem; 100 KB cap.
- **Checks** (`checks.py`), one function each: `REGION` (blocked by an SCP, or not supported), `SCP_ACTION` (7 install actions matched against deny globs, installer role exceptions honoured), `EGRESS` (required domains against the allowlist, `*.` wildcards, region filled in), `TLS_INSPECTION` (inspection on, mutual-TLS domain not bypassed, our CA not trusted), `PRIVATE_ENDPOINTS` (only when there is no NAT: sts, ecr.api, ecr.dkr and s3), `K8S_VERSION` (inside the release window; an older cluster is a customer action, a newer one is fixed by a release that supports it, or reported as unsupported), `RELEASE_SKEW` (at most one minor behind the control plane, never ahead), `BOUNDARY`, `STANDING_ACCESS`.
- **Fixes** (`engine.py`). Each finding carries a patch to the document. It is applied alone and the checks are re-run: it must remove its own finding and add none. Then all patches are applied together and re-run; the eval requires nothing left.
- **Approval** (`engine.py`). Drafting requests needs a non-empty approver and the hash of the proposed plan; a stale hash is refused (409), a plan with nothing for the customer is refused (409). Entries are chained by sha256. Nothing is persisted and nothing is sent.
- **Agent log.** Each check maps to one read-only AWS call (organizations:ListPolicies, ec2:DescribeVpcEndpoints, eks:DescribeCluster, iam:GetRole, sts:GetCallerIdentity, ec2:DescribeNetworkAcls); a test fails if any logged action is not a List, Describe or Get call.
- **Model path** (`llm.py`). One call per note (90 tokens) to `{LLM_GATEWAY_URL}/v1/chat/completions` with the visitor id forwarded. A gateway error, an offline tier or an ungrounded reply gives the template, labelled.
- **Eval** (`evaluate.py`). Three accounts with stored answer keys of exact check codes (ten expected findings across eight codes, plus a control that must pass); precision, recall and fix verification each have a floor of 1.0, and the tests break a key and give the control a fault to prove the eval can fail.
- **Limits.** This is Python and a simplified model of AWS policy evaluation: the SCP check covers action denies, exceptions by role name and region guards, not condition keys in general. A production preflight would read the real account through the AWS APIs, in Go or TypeScript beside the Pulumi that does the install; this demo shows the decision logic and the approval boundary only.

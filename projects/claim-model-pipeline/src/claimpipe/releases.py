"""The releases a reviewer can push through the pipeline."""

from __future__ import annotations

_ARN = "arn:aws:bedrock:us-east-1::foundation-model/anthropic.claude-3-haiku-20240307-v1:0"


def _plan(actions: list[str], resource: str, extra: list[dict] | None = None) -> dict:
    """The shape of `terraform show -json`, trimmed to what the scan reads."""
    policy = {"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Action": actions, "Resource": resource}]}
    return {"resource_changes": [{"address": "module.bedrock.aws_iam_role_policy.invoke", "type": "aws_iam_role_policy",
                                  "change": {"actions": ["update"], "after": {"policy": policy}}}, *(extra or [])]}


SAFE_PLAN = _plan(["bedrock:InvokeModel"], _ARN)
_OPEN_SG = {"address": "aws_security_group_rule.sftp_in", "type": "aws_security_group_rule",
            "change": {"actions": ["create"], "after": {"type": "ingress", "from_port": 22, "cidr_blocks": ["0.0.0.0/0"]}}}

# canary: per traffic step, (error rate, p95 ms) observed for the candidate. Baseline is 0.8 % and 900 ms.
_CALM = {5: (0.008, 910), 25: (0.009, 930), 100: (0.008, 925)}

RELEASES = {
    "good": {"title": "Wider surgery phrasing", "version": "v2", "baseline": "v1", "author": "dana", "plan": SAFE_PLAN, "canary": _CALM,
             "diff": "extractor: surgery rule now matches 'surgical consult' and 'fusion advised'"},
    "opioid-regression": {"title": "Drug list cleanup", "version": "v3", "baseline": "v2", "author": "dana", "plan": SAFE_PLAN, "canary": _CALM,
                          "diff": "extractor: opioid list shortened to generic names 'oxycodone, hydrocodone, morphine'"},
    "iam-wildcard": {"title": "Quick fix for AccessDenied", "version": "v2", "baseline": "v1", "author": "sam", "canary": _CALM,
                     "plan": _plan(["bedrock:*"], "*", [_OPEN_SG]), "diff": "terraform: model role widened to bedrock:* and SSH opened for the SFTP drop"},
    "slow-canary": {"title": "Longer extraction prompt", "version": "v2", "baseline": "v1", "author": "sam", "plan": SAFE_PLAN,
                    "canary": {5: (0.009, 960), 25: (0.031, 1840), 100: (0.03, 1900)},
                    "diff": "prompt: added twelve worked examples to the extraction prompt"},
}

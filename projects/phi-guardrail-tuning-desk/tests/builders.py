"""Small guardrails and traces, so each test shows the whole case it was worked out on."""

import json

from guardtune.traces import parse_traces
from guardtune.workspace import Workspace, load


def tf(*blocks: str) -> str:
    body = "\n".join(blocks)
    return f'''resource "aws_bedrock_guardrail" "main" {{
  name                      = "care"
  kms_key_arn               = var.key
  blocked_input_messaging   = "Stopped."
  blocked_outputs_messaging = "Stopped."
{body}
}}
'''


def content(name: str, inp: str, out: str = "NONE") -> str:
    return f'''  content_policy_config {{
    filters_config {{
      type            = "{name}"
      input_strength  = "{inp}"
      output_strength = "{out}"
    }}
  }}'''


def pii(name: str, action: str) -> str:
    return f'''  sensitive_information_policy_config {{
    pii_entities_config {{
      type   = "{name}"
      action = "{action}"
    }}
  }}'''


def regex(name: str, pattern: str, action: str) -> str:
    return f'''  sensitive_information_policy_config {{
    regexes_config {{
      name    = "{name}"
      pattern = {json.dumps(pattern)}
      action  = "{action}"
    }}
  }}'''


def topic(name: str) -> str:
    return f'''  topic_policy_config {{
    topics_config {{
      name       = "{name}"
      type       = "DENY"
      definition = "Anything about {name}."
    }}
  }}'''


def grounding(threshold: float) -> str:
    return f'''  contextual_grounding_policy_config {{
    filters_config {{
      type      = "GROUNDING"
      threshold = {threshold}
    }}
  }}'''


def trace(rid, route="ward", text="hello", side="INPUT", label="serve", sensitive=(), blocked=None, **hits):
    """hits: content={"VIOLENCE": "LOW"}, topics=[...], pii={"NAME": "Rosa"}, score=0.7"""
    act = "BLOCKED" if blocked is not False else "NONE"
    a = {}
    if "content" in hits:
        filters = [{"type": k, "confidence": v, "action": act} for k, v in hits["content"].items()]
        a["contentPolicy"] = {"filters": filters}
    if "topics" in hits:
        a["topicPolicy"] = {"topics": [{"name": t, "type": "DENY", "action": act} for t in hits["topics"]]}
    if "pii" in hits:
        entities = [{"type": k, "match": v, "action": act} for k, v in hits["pii"].items()]
        a["sensitiveInformationPolicy"] = {"piiEntities": entities}
    if "regex" in hits:
        a.setdefault("sensitiveInformationPolicy", {})["regexes"] = [
            {"name": n, "match": m, "action": act} for n, m in hits["regex"].items()]
    if "score" in hits:
        a["contextualGroundingPolicy"] = {"filters": [{"type": "GROUNDING", "score": hits["score"], "action": act}]}
    return {"requestId": rid, "route": route, "source": side, "text": text, "label": label,
            "sensitive": list(sensitive), "assessments": [a] if a else []}


def ws(terraform: str, traces: list[dict], floor: str = "") -> Workspace:
    return load(terraform, floor, json.dumps(traces))


__all__ = ["content", "grounding", "parse_traces", "pii", "regex", "tf", "topic", "trace", "ws"]

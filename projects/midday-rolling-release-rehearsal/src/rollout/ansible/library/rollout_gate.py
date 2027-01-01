#!/usr/bin/python
"""Ask Prometheus whether the batch just updated may stay, after it has been watched."""

import json
from urllib.parse import urlencode
from urllib.request import urlopen

from ansible.module_utils.basic import AnsibleModule
from ansible.module_utils.gate_rule import decide


def query(url, expr):
    with urlopen(f"{url}/api/v1/query?{urlencode({'query': expr})}", timeout=5) as answer:
        return json.load(answer)["data"]["result"]


def total(url, expr):
    result = query(url, expr)
    return int(float(result[0]["value"][1])) if result else 0


def main():
    module = AnsibleModule(argument_spec={
        "url": {"required": True}, "new": {"required": True}, "old": {"required": True},
        "servers": {"type": "list", "elements": "str", "required": True}, "watch": {"type": "int", "required": True},
        "least": {"type": "int", "required": True},
    })
    p = module.params
    url, watch = p["url"], p["watch"]
    numbers = {}
    for side in ("new", "old"):
        for kind, match in (("requests", ""), ("failed", ',outcome="failed"')):
            series = f'lb_requests_total{{version="{p[side]}"{match}}}'
            numbers[f"{side}_{kind}"] = total(
                url, f"(sum({series}) or vector(0)) - (sum({series} offset {watch}s) or vector(0))"
            )
    batch = "|".join(p["servers"])
    alerts = sorted({
        r["metric"]["alertname"]
        for selector in ('ALERTS{alertstate="firing",alertname="NewVersionErrorRate"}',
                         f'ALERTS{{alertstate="firing",alertname="MemoryGrowing",server=~"{batch}"}}')
        for r in query(url, selector)
    })
    verdict = decide(numbers["new_requests"], p["least"], alerts)
    result = dict(changed=False, verdict=verdict, alerts=alerts, least=p["least"], **numbers)
    if verdict == "pass":
        module.exit_json(**result)
    reason = (f"not enough traffic to tell: {numbers['new_requests']} requests, {p['least']} needed"
              if verdict == "not_enough" else f"alert firing: {', '.join(alerts)}")
    module.fail_json(msg=reason, **result)


if __name__ == "__main__":
    main()

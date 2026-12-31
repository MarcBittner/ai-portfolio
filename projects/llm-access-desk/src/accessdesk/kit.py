import json
from pathlib import Path

from . import policy

RETRY = (Path(__file__).parent / "retry.py").read_text()
API = {
    "openai": {
        "env": "OPENAI_API_KEY", "url": "https://api.openai.com/v1/chat/completions",
        "py": '{"authorization": "Bearer " + os.environ["OPENAI_API_KEY"]}',
        "ps": '@{ authorization = "Bearer $env:OPENAI_API_KEY" }',
        "limit": "max_completion_tokens",
    },
    "claude": {
        "env": "ANTHROPIC_API_KEY", "url": "https://api.anthropic.com/v1/messages",
        "py": '{"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"}',
        "ps": '@{ "x-api-key" = $env:ANTHROPIC_API_KEY; "anthropic-version" = "2023-06-01" }',
        "limit": "max_tokens",
    },
}


def build(q):
    api = API[q["provider"]]
    name = f"{q['team']}-{q['env']}"
    plan = {
        "project": name, "vendor": q["provider"], "model_access": [q["tier"]],
        "service_key": f"svc-{name}", "directory_group": policy.DIRECTORY[q["team"]]["group"] or f"sg-ai-{q['team']}",
        "provisioned_by": "SCIM from the directory group", "owners": [o for o in (q["owner"], q["backup"]) if o],
        "secret_store": policy.STORES[q["store"]], "limits": policy.limits(q), "rotate_every_days": 90,
        "redaction_required": q["redaction"],
    }
    python = f'''{RETRY}

import os

status, _, body = call_with_retry(lambda: post_json(
    "{api['url']}",
    {api['py']},
    {{"model": os.environ["MODEL"], "{api['limit']}": {q['output_tokens']},
     "messages": [{{"role": "user", "content": "Say hello in five words."}}]}},
))
print(status, body)
'''
    ps = f'''$ErrorActionPreference = 'Stop'
$headers = {api['ps']}
$body = @{{ model = $env:MODEL; {api['limit']} = {q['output_tokens']}
          messages = @(@{{ role = 'user'; content = 'Say hello in five words.' }}) }} | ConvertTo-Json -Depth 5

foreach ($attempt in 0..5) {{
    try {{
        Invoke-RestMethod -Method Post -Uri '{api['url']}' -Headers $headers -ContentType 'application/json' -Body $body
        break
    }} catch {{
        $status = [int]$_.Exception.Response.StatusCode
        if ($status -notin 429, 500, 502, 503, 529 -or $attempt -eq 5) {{ throw }}
        $after = 0
        try {{ $after = $_.Exception.Response.Headers.RetryAfter.Delta.TotalSeconds }} catch {{ }}
        Start-Sleep -Milliseconds ([int](1000 * ($after + (Get-Random -Minimum 0.0 -Maximum ([math]::Min(30, [math]::Pow(2, $attempt)))))))
    }}
}}
'''
    steps = f'''# First call: {name}

1. You are in the directory group {plan['directory_group']}.
2. Key svc-{name} is in the {policy.STORES[q['store']]}. Never paste it into code or chat.
3. Set {api['env']} from the store, and MODEL to the model your project may use.
4. Run `python starter.py` or `./starter.ps1`.
5. Limits: {plan['limits']['requests_per_min']} requests a minute, ${q['budget_usd']:,.0f} a month. On 429 wait and retry; do not loop.
'''
    return {"README.md": steps, "provisioning-plan.json": json.dumps(plan, indent=2), "starter.py": python,
            "starter.ps1": ps, ".env.example": f"{api['env']}=\nMODEL=\n"}

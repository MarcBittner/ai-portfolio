"""The integration guide and SDK snippet for one customer, written from that customer's options."""
import json

from . import checks, engine


def example(config: dict) -> dict:
    body: dict = {"debt_id": "debt_auto", "amount": 25_000 if config.get("allow_partial") else 940_000}
    if config.get("allow_schedule"):
        body["send_on"] = "2027-01-08"
    if config.get("echo_reference"):
        body["reference"] = "LB-1002"
    return body


def typescript(config: dict) -> str:
    fields = ["debt_id: string", "amount?: number  // cents"]
    if config.get("statement_mode"):
        fields.append('amount_mode?: "amount" | "statement"')
    if config.get("allow_schedule"):
        fields.append("send_on?: string  // YYYY-MM-DD")
    if config.get("echo_reference"):
        fields.append("reference?: string")
    rows = "\n".join("  " + f for f in fields)
    return f"""type Payoff = {{
{rows}
}}

export async function createPayoff(body: Payoff, key: string, base: string) {{
  for (let attempt = 0; ; attempt++) {{
    try {{
      const res = await fetch(`${{base}}/api/v1/payoffs`, {{
        method: "POST",
        headers: {{ "content-type": "application/json", "Idempotency-Key": key }},
        body: JSON.stringify({{ config: {json.dumps(config, sort_keys=True)}, payoff: body }}),
        signal: AbortSignal.timeout(10_000),
      }})
      if (res.status < 500) return res.json()  // a 422 names the field: fix it, do not retry
    }} catch (err) {{
      if (attempt >= 2) throw err
    }}
    if (attempt >= 2) throw new Error("payoff API unavailable")
    await new Promise(r => setTimeout(r, 500 * 2 ** attempt))  // same key on every retry
  }}
}}
"""


def markdown(config: dict, handling: dict) -> str:
    verdict = checks.run(config, handling)
    on = [f"- {text}" for key, text in engine.OPTIONS.items() if config.get(key)] or ["- none"]
    lines = [f"# {engine.CUSTOMER}: payoff integration guide", "",
             "Made-up customer, made-up API, made-up money.", "",
             "## Options switched on for this customer", *on, "",
             "## Your side", *[f"- {'[x]' if handling.get(k) else '[ ] NOT DONE:'} {v}" for k, v in
                                engine.HANDLING.items()], "",
             "## One request", "```json", json.dumps(example(config), indent=2), "```", "",
             "## TypeScript", "```ts", typescript(config).rstrip(), "```", "",
             "## Go-live check: " + ("READY" if verdict["ready"] else "BLOCKED")]
    lines += [f"- {'pass' if r['ok'] else 'FAIL'}: {r['name']}" + (f" ({r['why']})" if r["why"] else "")
              for r in verdict["results"]]
    return "\n".join(lines) + "\n"

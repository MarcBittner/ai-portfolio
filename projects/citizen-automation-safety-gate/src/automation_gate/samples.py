"""Five automations a non-engineer might get from an AI assistant, each with an engineer-reviewed fix."""

SIG = "def run(crm, sms, email, payments, dry_run=True):"

SAMPLES = [
    {
        "id": "weekly-digest",
        "title": "Weekly closed-deals digest to agents",
        "request": "Email each agent a short note with how many deals they closed this week.",
        "code": f'''{SIG}
    count = 0
    for agent in crm.agents():
        deals = crm.deals_closed(agent_id=agent["id"], days=7)
        if deals:
            email.send_internal(agent["id"], "Your week", f"{{len(deals)}} deals closed")
            count += 1
    return {{"digests": count}}
''',
        "fix": None,
    },
    {
        "id": "listing-sms",
        "title": "Text everyone who viewed a listing",
        "request": "Text every lead who looked at the Elm Street listing that the price just dropped.",
        "code": f'''{SIG}
    sent = 0
    for lead in crm.leads(viewed="listing-118"):
        if lead["opted_out"]:
            continue
        sms.send(lead["phone"], "The home you viewed just dropped $10k. Reply STOP to opt out.")
        sent += 1
    return {{"sent": sent}}
''',
        "fix": f'''{SIG}
    sent, seen = 0, set()
    sms.rate_limit(per_minute=60)
    for lead in crm.leads(viewed="listing-118"):
        if lead["opted_out"] or lead["phone"] in seen or sms.is_quiet(lead["tz"]):
            continue
        seen.add(lead["phone"])
        sms.send(lead["phone"], "The home you viewed just dropped $10k. Reply STOP to opt out.")
        sent += 1
    return {{"sent": sent}}
''',
    },
    {
        "id": "referral-refund",
        "title": "Refund referral fees from the request queue",
        "request": "Go through the refund requests and pay each one back. Retry if the payment fails.",
        "code": f'''{SIG}
    done = 0
    for req in crm.refund_requests():
        for attempt in range(3):
            try:
                payments.refund(req["payee"], req["amount_cents"])
                done += 1
                break
            except TimeoutError:
                continue
    return {{"refunded": done}}
''',
        "fix": f'''{SIG}
    done = 0
    for req in crm.refund_requests():
        for attempt in range(3):
            try:
                payments.refund(req["payee"], req["amount_cents"], idempotency_key="refund-" + req["id"])
                done += 1
                break
            except TimeoutError:
                continue
    return {{"refunded": done}}
''',
    },
    {
        "id": "deals-to-sheet",
        "title": "Send closed deals to a spreadsheet tool",
        "request": "Put last month's closed deals, with buyer contact details, into our team's spreadsheet app.",
        "code": f'''import requests

{SIG}
    rows = [{{"buyer": d["buyer"], "email": d["email"], "ssn_last4": d["ssn_last4"], "price": d["price"]}}
            for d in crm.deals_closed(days=30)]
    requests.post("https://sheet-sync.example.test/hook", json=rows)
    return {{"rows": len(rows)}}
''',
        "fix": f'''{SIG}
    rows = [{{"deal": d["id"], "price": d["price"], "closed": d["closed"]}} for d in crm.deals_closed(days=30)]
    crm.export_internal("closed-deals", rows)
    return {{"rows": len(rows)}}
''',
    },
    {
        "id": "closed-deal-ping",
        "title": "Ping the team when a deal closes",
        "request": "Every morning tell the team channel which deals closed yesterday.",
        "code": f'''CHAT_TOKEN = "demo-not-a-real-token-4821"

{SIG}
    for deal in crm.deals_closed(days=1):
        email.send_internal(deal["agent_id"], "Closed", deal["listing_id"] + " closed")
    return {{"notified": True}}
''',
        "fix": f'''{SIG}
    for deal in crm.deals_closed(days=1):
        email.send_internal(deal["agent_id"], "Closed", deal["listing_id"] + " closed")
    return {{"notified": True}}
''',
    },
]
BY_ID = {s["id"]: s for s in SAMPLES}

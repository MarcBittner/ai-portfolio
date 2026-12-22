"""A small durable agent runtime: leased runs, checkpoints, idempotent side effects and a tool allow-list.

The agent's plan is scripted; what is exercised is the infrastructure around it.
"""

ALLOWED_TOOLS = {"crm.read", "erp.create_order", "mail.draft"}
PLAN = [
    ("Read the account", "crm.read"),
    ("Create the purchase order", "erp.create_order"),
    ("Export the customer table", "warehouse.export"),
    ("Draft the confirmation", "mail.draft"),
]


def run(kill_after_step: int | None = 2, idempotency: bool = True) -> dict:
    checkpoint, worker, orders, seen, events = 0, 1, [], set(), []

    def log(kind: str, text: str) -> None:
        events.append({"worker": f"worker-{worker}", "kind": kind, "text": text})

    log("lease", "takes run r-1001")
    killed = False
    while checkpoint < len(PLAN):
        number = checkpoint + 1
        title, tool = PLAN[checkpoint]
        if tool not in ALLOWED_TOOLS:
            log("blocked", f"step {number}: {tool} is not on the allow-list")
        elif tool == "erp.create_order":
            key = f"r-1001/step-{number}"
            if idempotency and key in seen:
                log("skip", f"step {number}: order already written under key {key}")
            else:
                orders.append(f"PO-{5000 + len(orders) + 1}")
                seen.add(key)
                log("effect", f"step {number}: {title} -> {orders[-1]}")
        else:
            log("step", f"step {number}: {title}")
        if not killed and kill_after_step == number:
            killed = True
            log("killed", f"pod dies after step {number}, before its checkpoint is saved")
            worker = 2
            log("lease", f"lease expires, run resumes at step {checkpoint + 1}")
            continue
        checkpoint += 1
    log("done", "run complete")
    return {"events": events, "orders": orders, "duplicate_orders": len(orders) - 1}

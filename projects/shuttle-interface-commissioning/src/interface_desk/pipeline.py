"""Deterministic simulation of one pallet move across ERP, WMS, WCS and the PLC."""

LB_PER_KG = 2.20462
RATED_KG = 1200
LIFT_SECONDS_PER_LEVEL = 1.5

CHANGES = {
    "CR-101": {
        "title": "Convert ERP pallet weight from pounds to kilograms",
        "link": "ERP to WMS",
        "setting": "convert_weight",
        "before": "weight copied as sent (pounds read as kilograms)",
        "after": "weight_lb divided by 2.20462 into weight_kg",
    },
    "CR-102": {
        "title": "Write the PLC target by field name, not by position",
        "link": "WCS to PLC",
        "setting": "map_location_by_name",
        "before": "slot aisle, level, position copied into PLC words that expect level, aisle, position",
        "after": "Target.Aisle, Target.Level, Target.Position written by name",
    },
    "CR-103": {
        "title": "PLC ignores a move telegram it has already executed",
        "link": "WCS to PLC",
        "setting": "dedupe_telegrams",
        "before": "every telegram starts a move, including a resend",
        "after": "a repeated telegram_id returns the first result",
    },
    "CR-104": {
        "title": "Raise the WCS move timeout to cover the longest lift travel",
        "link": "WCS to PLC",
        "setting": "long_move_timeout",
        "before": "timeout 5 s",
        "after": "timeout 15 s",
    },
}

TESTS = {
    "FAT-01": {"stage": "FAT", "name": "Store one pallet in the bench rack", "slot": (2, 2, 4), "weight_lb": 1100},
    "FAT-02": {"stage": "FAT", "name": "Order message carries every required field", "slot": (1, 1, 1), "weight_lb": 900},
    "SAT-01": {"stage": "SAT", "name": "Store to aisle 1, level 3 on site", "slot": (1, 3, 12), "weight_lb": 1150},
    "SAT-02": {"stage": "SAT", "name": "PLC acknowledgement is lost once", "slot": (2, 2, 3), "weight_lb": 1050, "drop_ack": True},
    "SAT-03": {"stage": "SAT", "name": "Lift travels to the top level", "slot": (6, 6, 3), "weight_lb": 1000},
    "UAT-01": {"stage": "UAT", "name": "Accept a 2,600 lb pallet in a 1,200 kg rack", "slot": (3, 3, 9), "weight_lb": 2600},
    "UAT-02": {"stage": "UAT", "name": "ERP stock shows where the pallet really is", "slot": (3, 2, 2), "weight_lb": 950},
}


def code(slot):
    aisle, level, position = slot
    return f"A{aisle:02d}-L{level:02d}-P{position:02d}"


def run_test(test_id, settings):
    case = TESTS[test_id]
    aisle, level, position = case["slot"]
    want = code(case["slot"])
    trace = []

    def hop(source, target, protocol, message, payload, fault=None):
        trace.append({"from": source, "to": target, "protocol": protocol, "message": message, "payload": payload, "fault": fault})

    def done(passed, finding, change=None):
        return {"test_id": test_id, "passed": passed, "finding": finding, "change": change, "trace": trace}

    weight_lb = case["weight_lb"]
    order = {"order_id": f"PO-{test_id}", "pallet_id": f"PAL-{test_id}", "sku": "SKU-4471", "weight_lb": weight_lb}
    hop("ERP", "WMS", "REST / JSON", "inbound.order", order)

    weight_kg = round(weight_lb / LB_PER_KG) if settings["convert_weight"] else weight_lb
    task = {"task_id": f"T-{test_id}", "pallet_id": order["pallet_id"], "slot": want, "weight_kg": weight_kg}
    if weight_kg > RATED_KG:
        hop("WMS", "ERP", "REST / JSON", "inbound.reject", task,
            f"WMS read {weight_kg} kg and rejected the pallet. It weighs {round(weight_lb / LB_PER_KG)} kg.")
        return done(False, f"{weight_lb} lb was read as {weight_kg} kg, over the {RATED_KG} kg rating.", "CR-101")
    hop("WMS", "WCS", "REST / JSON", "storage.task", task)

    if settings["map_location_by_name"]:
        target = {"Aisle": aisle, "Level": level, "Position": position}
    else:
        target = {"Aisle": level, "Level": aisle, "Position": position}
    telegram = {"telegram_id": f"MV-{test_id}-1", "Target": target}
    wrong = (target["Aisle"], target["Level"]) != (aisle, level)
    actual = code((target["Aisle"], target["Level"], target["Position"]))
    hop("WCS", "PLC", "TCP telegram", "shuttle.move", telegram,
        f"The task says aisle {aisle}, level {level}. The telegram says aisle {target['Aisle']}, level {target['Level']}." if wrong else None)

    travel = round(target["Level"] * LIFT_SECONDS_PER_LEVEL, 1)
    timeout = 15 if settings["long_move_timeout"] else 5
    if travel > timeout:
        hop("PLC", "WCS", "TCP telegram", "shuttle.ack", {"telegram_id": telegram["telegram_id"], "travel_s": travel},
            f"The ack arrives after {travel} s. WCS gave up at {timeout} s and faulted the aisle.")
        return done(False, f"Lift needs {travel} s, WCS waits {timeout} s. The shuttle is stopped with a pallet on board.", "CR-104")

    moves = 1
    if case.get("drop_ack"):
        hop("PLC", "WCS", "TCP telegram", "shuttle.ack", {"telegram_id": telegram["telegram_id"]}, "Lost on the network. WCS never receives it.")
        deduped = settings["dedupe_telegrams"]
        moves = 1 if deduped else 2
        hop("WCS", "PLC", "TCP telegram", "shuttle.move (resend)", telegram,
            None if deduped else "PLC runs the same move again, into a slot that is now occupied.")

    hop("PLC", "WCS", "TCP telegram", "shuttle.ack", {"telegram_id": telegram["telegram_id"], "moves_executed": moves, "at": actual})
    hop("WCS", "WMS", "REST / JSON", "task.complete", {"task_id": task["task_id"], "status": "stored", "slot": want})
    hop("WMS", "ERP", "REST / JSON", "stock.confirm", {"pallet_id": order["pallet_id"], "slot": want},
        f"ERP records {want}. The pallet is at {actual}." if wrong else None)

    if wrong:
        return done(False, f"Pallet stored at {actual}, but WMS and ERP record {want}.", "CR-102")
    if moves > 1:
        return done(False, f"One move executed {moves} times after a lost acknowledgement.", "CR-103")
    return done(True, f"Pallet at {want}, one move, ERP stock agrees.")


def interface_document(settings):
    def rule(change_id):
        change = CHANGES[change_id]
        return change["after"] if settings[change["setting"]] else change["before"]

    return "\n".join(
        [
            "# Interface requirements: ERP, WMS, WCS, PLC",
            "",
            "| Link | Transport | Message | Required fields | Current rule |",
            "|---|---|---|---|---|",
            f"| ERP to WMS | REST / JSON | inbound.order | order_id, pallet_id, sku, weight_lb | {rule('CR-101')} |",
            "| WMS to WCS | REST / JSON | storage.task | task_id, pallet_id, slot, weight_kg | rack rating 1,200 kg |",
            f"| WCS to PLC | TCP telegram | shuttle.move | telegram_id, Target.Aisle, Target.Level, Target.Position | {rule('CR-102')} |",
            f"| WCS to PLC | TCP telegram | shuttle.move resend | same telegram_id | {rule('CR-103')} |",
            f"| PLC to WCS | TCP telegram | shuttle.ack | telegram_id, moves_executed, at | {rule('CR-104')} |",
            "| WMS to ERP | REST / JSON | stock.confirm | pallet_id, slot | sent after task.complete |",
            "",
        ]
    )

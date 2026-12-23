"""Plain-text maintenance record for the property book."""

from datetime import date

from .plan import FIXES, kit, plan
from .rehearse import rehearse


def record(kit_id: str, fixes, technician: str) -> str:
    p = plan(kit_id, fixes)
    run = rehearse(kit_id, fixes)
    k = kit(kit_id)
    rows = [
        "MAINTENANCE RECORD (sample data)",
        f"Date: {date.today().isoformat()}",
        f"Equipment: {k['name']}",
        f"Technician: {technician.strip() or '________'}",
        f"Work: software update {p['from']} to {p['to']}",
        f"Result: {'COMPLETE' if run['ok'] else 'NOT COMPLETE, previous version still running'}",
        f"Version now running: {run['running']}",
        "",
        "Preflight:",
        *[f"  [{'PASS' if c['ok'] else 'FAIL'}] {c['title']}: {c['detail']}" for c in p["checks"]],
        "",
        "Changes made before the update:",
        *([f"  - {FIXES[f]}" for f in p["fixes"]] or ["  none"]),
        "",
        "Media carried:",
        *[f"  {i['name']}:{i['tag']}  {i['size_mb']} MB  {i['digest'][:19]}" for i in p["images"]],
        "",
        "Signature: ______________________",
    ]
    return "\n".join(rows) + "\n"
